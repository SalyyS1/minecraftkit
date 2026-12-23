#!/usr/bin/env python3
"""Bring a finished data pack or resource pack to another Minecraft version, or make one zip that works on several.

    pack_port.py all PACK [OUT.zip]              one zip for 1.21.11 and everything after it: the old files stay as they are,
                                                 folders beside them ("overlays") hold only what is different in 26.1, 26.2 ...
    pack_port.py to 26.3 PACK [OUT.zip]          the pack for one version only
    pack_port.py look PACK [--mc 26.3]           change nothing, say what would change and what cannot be translated

PACK is a zip or a folder. A download with several packs inside (data pack and resource pack beside a README) works too: every
pack in it is brought along and the rest stays. Without OUT the result lies beside PACK with the version in its name.

It translates forwards from 1.21.11. What it cannot translate it says in sentences, with the file and what to do. A pack that
loads is not yet a pack that works: afterwards  mckit.py check --deep  starts the official server with it, and somebody has to
trigger each thing once. Guide: references/moving-between-versions.md

Python: pack_port.port(files, "data", "26.3") and pack_port.bundle(files, "data"); files = {path: bytes} of one pack.
"""
from __future__ import annotations

import argparse
import functools
import io
import json
import math
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mc_versions  # noqa: E402

KIT = Path(__file__).resolve().parents[1]
MC = "minecraft:"
FIRST = "1.21.11"                                                       # the oldest form this script can read
OPEN_END = 9999                                                         # the newest form is also the best guess for a version that comes later
DATE = (2025, 12, 1, 0, 0, 0)


@functools.lru_cache(maxsize=1)
def changes() -> dict:
    """Names that Mojang moved, per version: tags, sounds, pictures."""
    return json.loads((KIT / "data" / "pack-changes.json").read_text(encoding="utf-8"))


def bare(name) -> str:
    return name.removeprefix(MC) if isinstance(name, str) else ""


def full(name: str) -> str:
    return name if ":" in name else MC + name


# ================================================================ SNBT, the notation inside commands
class Word(str):
    """A value exactly as it was written, without quotes: 1b, 0.5f, true, stone, $(name), [I;1,2]."""


class Text(str):
    """A string in quotes. `raw` keeps the quotes and escapes, so that an untouched text is written back letter by letter."""
    raw: str = ""


class SnbtError(ValueError):
    pass


BARE = re.compile(r"(?:[A-Za-z0-9_.+-]|\$\([A-Za-z0-9_]*\))+")


def _space(s: str, i: int) -> int:
    while i < len(s) and s[i] in " \t\r\n":
        i += 1
    return i


def _quoted(s: str, i: int) -> tuple[Text, int]:
    end = i + 1
    while end < len(s) and s[end] != s[i]:
        end += 2 if s[end] == "\\" else 1
    if end >= len(s):
        raise SnbtError("a quote is never closed")
    inner = s[i + 1:end]
    text = Text(re.sub(r"\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)", lambda m: chr(int(m[1][1:], 16)) if m[1][0] in "ux" and len(m[1]) > 1 else {"n": "\n", "t": "\t", "s": " "}.get(m[1], m[1]), inner) if "\\" in inner else inner)
    text.raw = s[i:end + 1]
    return text, end + 1


def read_snbt(s: str, i: int = 0):
    """(value, position behind it). Objects become dict, lists list, everything else Word or Text."""
    i = _space(s, i)
    if i >= len(s):
        raise SnbtError("the text ends too early")
    if s[i] in "\"'":
        return _quoted(s, i)
    if s[i] == "{":
        out, i = {}, _space(s, i + 1)
        while s[i:i + 1] != "}":
            if s[i:i + 1] in ("'", '"') and s[i:i + 1]:
                key, i = _quoted(s, i)
            else:
                found = BARE.match(s, i)
                if not found:
                    raise SnbtError(f"no name at column {i + 1}")
                key, i = Word(found[0]), found.end()
            i = _space(s, i)
            if s[i:i + 1] != ":":
                raise SnbtError(f"no colon at column {i + 1}")
            out[key], i = read_snbt(s, i + 1)
            i = _space(s, i)
            if s[i:i + 1] == ",":
                i = _space(s, i + 1)
            elif s[i:i + 1] != "}":
                raise SnbtError(f"no comma at column {i + 1}")
        return out, i + 1
    if s[i] == "[":
        if re.match(r"\[[BIL];", s[i:i + 3]):
            end = s.find("]", i)
            if end < 0:
                raise SnbtError("a list is never closed")
            return Word(s[i:end + 1]), end + 1
        out, i = [], _space(s, i + 1)
        while s[i:i + 1] != "]":
            value, i = read_snbt(s, i)
            out.append(value)
            i = _space(s, i)
            if s[i:i + 1] == ",":
                i = _space(s, i + 1)
            elif s[i:i + 1] != "]":
                raise SnbtError(f"no comma at column {i + 1}")
        return out, i + 1
    found = BARE.match(s, i)
    if not found:
        raise SnbtError(f"unexpected {s[i]!r} at column {i + 1}")
    return Word(found[0]), found.end()


def write_snbt(value) -> str:
    if isinstance(value, Text) and value.raw:
        return value.raw
    if isinstance(value, Word):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dict):
        return "{" + ",".join((str(k) if isinstance(k, Word) or re.fullmatch(r"[A-Za-z0-9_.+-]+", k) else write_snbt(k)) + ":" + write_snbt(v) for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(write_snbt(v) for v in value) + "]"
    return repr(value)


def skip(s: str, i: int, stop: str) -> int:
    """Position of the first character of `stop` that is not inside quotes or brackets; the end of the text otherwise."""
    depth = 0
    while i < len(s):
        c = s[i]
        if not depth and c in stop:
            return i
        if c in "\"'":
            end = i + 1
            while end < len(s) and s[end] != c:
                end += 2 if s[end] == "\\" else 1
            i = end
        elif c in "[{":
            depth += 1
        elif c in "]}":
            depth -= 1
        i += 1
    return len(s)


# ================================================================ the rules
# Fields of advancement triggers that describe an entity.
ENTITIES = {"player", "entity", "parent", "partner", "child", "villager", "zombie", "source", "projectile", "bystander", "lightning", "cause"}
RENAMED_FIELDS = {"recipe_crafted": ("recipe_id", "recipes"), "crafter_recipe_crafted": ("recipe_id", "recipes"), "recipe_unlocked": ("recipe", "recipes"), "enter_block": ("block", "blocks"),
                  "slide_down_block": ("block", "blocks"), "bee_nest_destroyed": ("block", "blocks"), "player_generates_container_loot": ("loot_table", "loot_tables")}
STATE_KEYS = {"block_state", "BlockState", "carriedBlockState", "DisplayState", "inBlockState", "output_state"}
PROVIDERS = {"copy_properties_provider": "copy_properties", "dual_noise_provider": "dual_noise", "noise_provider": "noise", "noise_threshold_provider": "noise_threshold", "randomized_int_state_provider": "randomized_int",
             "rotated_block_provider": "rotated", "rule_based_state_provider": "rule_based", "simple_state_provider": "simple", "weighted_state_provider": "weighted"}
ROTATED = re.compile(r"^(?:minecraft:)?(?!.*wall_)[a-z_]+_(?:sign|banner)$")
SILENCE = "intentionally_empty"
# Recipes that were nothing but a name; since 26.1 they list their ingredients.
SPECIAL = {"crafting_decorated_pot", *(f"crafting_special_{n}" for n in ("armordye", "mapcloning", "tippedarrow", "bookcloning", "shielddecoration", "bannerduplicate", "firework_rocket", "firework_star", "firework_star_fade", "mapextending"))}
# Kinds of files whose form changed so much in 26.3 that a rule cannot do it.
LAND = {"worldgen/noise_settings": "the shape of the land", "worldgen/density_function": "the shape of the land", "worldgen/noise": "noise for the land", "worldgen/configured_carver": "caves", "worldgen/carver": "caves"}


class Port:
    """The rules from one version to another. `done` counts what was translated; `open` lists what a person has to look at."""

    def __init__(self, start: str, target: str):
        self.start, self.target = mc_versions.forms().index(start), mc_versions.forms().index(target)
        self.done: Counter = Counter()
        self.open: list[dict] = []
        self.file, self.line = "", 0

    def at(self, version: str) -> bool:
        """Is the change that came with this version on the way?"""
        return self.start < mc_versions.forms().index(version) <= self.target

    def note(self, text: str) -> None:
        self.done[text] += 1

    def ask(self, code: str, problem: str, do: str) -> None:
        entry = {"code": code, "file": self.file + (f" line {self.line}" if self.line else ""), "problem": problem, "do": do}
        if entry not in self.open:
            self.open.append(entry)

    # ------------------------------------------------------------ names
    def tag(self, name: str, kind: str = "") -> str:
        """The name of a tag, without #. kind = block, item, entity_type ... when it is known."""
        path = bare(name) if ":" in name else name
        if name.partition(":")[0] not in ("minecraft", name):
            return name
        for version, table in changes()["tags"].items():
            if self.at(version):
                for registry, names in table.items():
                    if path in names and (not kind or kind == registry):
                        self.note(f"tags: {path} is called {names[path]} ({version})")
                        path, name = names[path], (MC if ":" in name else "") + names[path]
        return name

    def tags_in(self, value, kind: str = ""):
        """Every #tag in a value of a file."""
        if isinstance(value, str) and value.startswith("#"):
            new = self.tag(value[1:], kind)
            return value if new == value[1:] else "#" + new
        if isinstance(value, list):
            return [self.tags_in(v, kind) for v in value]
        if isinstance(value, dict):
            return {k: self.tags_in(v, kind) for k, v in value.items()}
        return value

    # ------------------------------------------------------------ blocks
    def state(self, value, compact: bool = False):
        """A block with its properties. 26.1 turned the default direction of signs and banners round, 26.3 renamed both fields."""
        if not isinstance(value, dict):
            return value
        name = value.get("Name", value.get("id"))
        if not isinstance(name, str):
            return value
        old = "Name" in value
        props = value.get("Properties" if old else "properties")
        if self.at("26.1") and ROTATED.match(name) and not (isinstance(props, dict) and "rotation" in props):
            props = {**(props if isinstance(props, dict) else {}), "rotation": Text("0")}
            self.note("signs and banners: direction written down, its default changed (26.1)")
            value = {("Name" if old else "id"): name, ("Properties" if old else "properties"): props}
        if old and self.at("26.3"):
            self.note("blocks: Name and Properties are called id and properties (26.3)")
            return name if compact and not props else {"id": name, **({"properties": props} if props is not None else {})}
        return value

    def provider(self, value):
        """What decides which block is set, for example in an enchantment."""
        if isinstance(value, list):
            return [self.provider(v) for v in value]
        if not isinstance(value, dict):
            return value
        if set(value) <= {"Name", "Properties"} and isinstance(value.get("Name"), str):
            return self.state(value)
        out = {k: self.provider(v) for k, v in value.items()}
        kind = bare(value.get("type"))
        if self.at("26.3") and kind in PROVIDERS:
            out["type"] = MC + PROVIDERS[kind]
            self.note("block providers have shorter names (26.3)")
        return out

    # ------------------------------------------------------------ items
    def component(self, name: str, value, test: bool = False) -> list[tuple]:
        """One component of an item, as the pairs it became. test: it stands behind ~ in a condition."""
        b, out = bare(name), name
        if self.at("26.3"):
            if b == "swing_animation":
                self.note("items: swing_animation is now attack_animation and interact_animation (26.3)")
                return [(name.replace("swing_animation", "attack_animation"), value), (name.replace("swing_animation", "interact_animation"), value)]
            if b == "map_color":
                self.note("items: map_color is gone (26.3)")
                return []
            if b == "pot_decorations" and isinstance(value, list):
                self.note("items: the four sides of a pot have names (26.3)")
                return [(name, dict(zip(("back", "left", "right", "front"), value)))]
            if b == "potion_contents" and test and not (isinstance(value, dict) and ({"potions", "effects"} & set(value))):
                self.note("conditions on potions name their field (26.3)")
                return [(name, {"potions": value})]
            if b == "provides_trim_material" and isinstance(value, dict) and "asset_name" in value:
                return [(name, self.trim_material(value, "minecraft"))]
        if b in ("container", "bundle_contents", "charged_projectiles", "use_remainder", "death_protection"):
            value = self.nbt(value)
        elif b in ("entity_data", "block_entity_data", "bucket_entity_data"):
            value = self.nbt(value)
        elif b == "tooltip_display" and isinstance(value, dict) and isinstance(value.get("hidden_components"), list):
            value = {**value, "hidden_components": self.component_names(value["hidden_components"])}
        if self.at("26.4") and not test:
            if b == "consumable" and isinstance(value, dict):
                value = self.sounds(value, {"sound": "entity.generic.eat"})
            elif b == "equippable" and isinstance(value, dict):
                value = self.sounds(value, {"equip_sound": "item.armor.equip_generic", **({"shearing_sound": "item.shears.snip"} if str(value.get("can_be_sheared", "")) in ("true", "True", "1b") else {})})
            elif isinstance(value, str) and bare(value) == SILENCE:
                value = {"sound_id": MC + SILENCE}
        return [(out, value)]

    def sounds(self, value: dict, usual: dict[str, str]) -> dict:
        """26.4: a sound that is left out is silence; before, the usual one was played, and silence had a name of its own."""
        out = dict(value)
        for field, sound in usual.items():
            if field not in out:
                out[field] = MC + sound
                self.note("items: the usual sound is written down, without it 26.4 is silent (26.4)")
            elif bare(out[field]) == SILENCE:
                del out[field]
                self.note("items: silence is a sound that is left out (26.4)")
        return out

    def component_names(self, names: list) -> list:
        out = []
        for name in names:
            b = bare(name)
            if self.at("26.3") and b in ("swing_animation", "map_color"):
                out += [] if b == "map_color" else [name.replace("swing_animation", n) for n in ("attack_animation", "interact_animation")]
            else:
                out.append(name)
        return out

    def components(self, value, test: bool = False):
        if not isinstance(value, dict):
            return value
        out = {}
        for k, v in value.items():
            gone = k.startswith("!")
            for name, new in self.component(k[1:] if gone else k, v, test):
                name = f"!{name}" if gone else name
                out[k if name == k else name] = new
        return out

    def stack(self, value):
        """An item in a file: {id, count, components}."""
        return {k: self.components(v) if k == "components" else v for k, v in value.items()} if isinstance(value, dict) else value

    def item_test(self, value):
        """A condition on an item: {items, count, components, predicates}."""
        if not isinstance(value, dict):
            return value
        return {k: self.tags_in(v, "item") if k == "items" else self.components(v) if k == "components" else self.components(v, True) if k == "predicates" else v for k, v in value.items()}

    # ------------------------------------------------------------ data of entities, blocks and texts
    def nbt(self, value, key: str = ""):
        """Data as commands write it. Works by the names of the fields, so passengers, held items and texts inside are found too."""
        if isinstance(value, list):
            return [self.nbt(v, key) for v in value]
        if not isinstance(value, dict):
            return value
        if key in STATE_KEYS and "Name" in value:
            return self.state(value)
        if key == "state" and set(value) <= {"Name", "Properties"} and isinstance(value.get("Name"), str) and "Properties" in value:
            return self.state(value)
        out = {}
        for k, v in value.items():
            if k == "components" and isinstance(v, dict):
                out[k] = self.components(v)
            elif bare(k) == "custom_data":
                out[k] = v                                              # the pack's own notes
            else:
                out[k] = self.nbt(v, k)
        if self.at("26.3") and {"front_text", "back_text"} & set(out) and "allow_op_features" not in out and "click_event" in write_snbt([out.get("front_text", ""), out.get("back_text", "")]):
            out["allow_op_features"] = Word("1b")
            self.note("signs that run a command need allow_op_features (26.3)")
        return out

    # ------------------------------------------------------------ conditions
    def entity(self, value):
        """The description of an entity. Since 26.2 every part has its own key, like the components of an item."""
        if not isinstance(value, dict):
            return value
        new, out = self.at("26.2"), {}
        for key, v in value.items():
            k = bare(key)
            if k in ("vehicle", "passenger", "targeted_entity"):
                v = self.entity(v)
            elif k == "equipment" and isinstance(v, dict):
                v = {slot: self.item_test(i) for slot, i in v.items()}
            elif k == "slots" and isinstance(v, dict):
                v = {self.slot(slot): self.item_test(i) for slot, i in v.items()}
            elif k in ("location", "stepping_on", "movement_affected_by"):
                v = self.location(v)
            elif k in ("components", "predicates"):
                v = self.components(v, k == "predicates")
            elif k in ("type", "entity_type"):
                v = self.tags_in(v, "entity_type")
                k = "entity_type" if new else k
            elif k == "type_specific" and new and isinstance(v, dict):
                kind = bare(v.get("type"))
                self.note("conditions on entities: type_specific is part of the name (26.2)")
                out[f"{MC}type_specific/{'cube_mob' if kind == 'slime' else kind}"] = self.specific({a: b for a, b in v.items() if a != "type"})
                continue
            elif k.startswith("type_specific"):
                v = self.specific(v)
            if new and key == k or k == "entity_type" and new:
                self.note("conditions on entities: every part has a full name, type is entity_type (26.2)")
            out[MC + k if new else key] = v
        return out

    def specific(self, value):
        return {k: self.entity(v) if k in ("looking_at", "entity_struck") else v for k, v in value.items()} if isinstance(value, dict) else value

    def location(self, value):
        if not isinstance(value, dict):
            return value
        out = {k: self.block_test(v) if k == "block" else self.tags_in(v, "fluid") if k == "fluid" else self.tags_in(v) for k, v in value.items()}
        return out

    def block_test(self, value):
        """A condition on a block: {blocks, state, nbt, components, predicates}."""
        if not isinstance(value, dict):
            return value
        return {k: self.tags_in(v, "block") if k in ("blocks", "tag") else self.components(v, k == "predicates") if k in ("components", "predicates") else v for k, v in value.items()}

    def damage(self, value):
        """What a hit was: {tags, source_entity, direct_entity, is_direct}."""
        if not isinstance(value, dict):
            return value
        out = {k: self.entity(v) if k in ("source_entity", "direct_entity") else v for k, v in value.items()}
        if self.at("26.3") and isinstance(out.get("tags"), list):
            out["tags"] = [{**t, "id": t["id"] if str(t.get("id", "#")).startswith("#") else "#" + full(t["id"])} if isinstance(t, dict) else t for t in out["tags"]]
            self.note("kinds of damage are written with # (26.3)")
        return out

    def hit(self, value):
        """A hit in an advancement: {dealt, taken, blocked, type, source_entity}."""
        if not isinstance(value, dict):
            return value
        return {k: self.damage(v) if k == "type" else self.entity(v) if k == "source_entity" else v for k, v in value.items()}

    def condition(self, value):
        """One condition or a list of them, as loot tables, advancements, predicates and enchantments use them."""
        new = self.at("26.3")
        if isinstance(value, list):
            terms = [self.condition(v) for v in value]
            if not new:
                return terms
            self.note("a list of conditions is all_of (26.3)")
            return terms[0] if len(terms) == 1 else {"type": MC + "all_of", "terms": terms}
        if not isinstance(value, dict):
            return value
        key = "condition" if "condition" in value else "type"
        kind, out = bare(value.get(key)), {k: v for k, v in value.items() if k != key}
        if kind == "entity_properties" and "predicate" in out:
            out["predicate"] = self.entity(out["predicate"])
        elif kind == "damage_source_properties" and "predicate" in out:
            out["predicate"] = self.damage(out["predicate"])
        elif kind == "match_tool" and "predicate" in out:
            out["predicate"] = self.item_test(out["predicate"])
        elif kind == "location_check" and "predicate" in out:
            out["predicate"] = self.location(out["predicate"])
        elif kind == "entity_scores" and isinstance(out.get("scores"), dict):
            out["scores"] = {k: self.span(v) for k, v in out["scores"].items()}
        elif kind == "random_chance":
            out["chance"] = self.number(out.get("chance", 0), False)
        elif kind == "time_check":
            out["value"] = self.span(out.get("value", {}))
            if self.at("26.1") and "clock" not in out:
                out["clock"] = MC + "overworld"
                self.note("a check of the time names its clock (26.1)")
        for k in ("term", "terms"):
            if k in out:
                out[k] = [self.condition(v) for v in out[k]] if isinstance(out[k], list) else self.condition(out[k])
        if new:
            if key == "condition":
                self.note("conditions: the field condition is called type (26.3)")
            if kind == "reference":
                return out.get("name")
            if kind == "block_state_property":
                kind, out = "match_block", {"blocks": out.get("block"), **({"state": out["properties"]} if "properties" in out else {})}
            elif kind == "value_check":
                kind, out = "int_value_check", {"value": self.number(out.get("value", 0), True), "test": self.span(out.get("range", {}))}
            return {"type": MC + kind, **out}
        return {**({key: value[key]} if key in value else {}), **out}

    # ------------------------------------------------------------ numbers
    def number(self, value, whole: bool):
        """A number of a loot table. 26.3 keeps whole numbers and decimals apart, and every kind says its name."""
        if not self.at("26.3"):
            return value
        if isinstance(value, float) and whole:
            return math.floor(value + .5)                               # as the old game rounded; the new one would cut off
        if not isinstance(value, dict):
            return value
        kind = bare(value.get("type", "uniform"))
        if "type" not in value:
            self.note("numbers: a range says that it is uniform (26.3)")
        if kind == "constant":
            return self.number(value.get("value", 0), whole)
        if kind == "uniform":
            return {"type": MC + "uniform", "min": self.number(value.get("min", 0), whole), "max": self.number(value.get("max", 0), whole)}
        if kind == "sum":
            self.note("numbers: sum is called add (26.3)")
            return {"type": MC + "add", "inputs": [self.number(v, whole) for v in value.get("summands", value.get("operands", []))]}
        if kind == "binomial":
            made = {"type": MC + "binomial", "n": self.number(value.get("n", 0), True), "p": self.number(value.get("p", 0), False)}
            return made if whole else {"type": MC + "from_int", "input": made}
        if kind == "score":
            factor = value.get("scale", 1)
            made = {"type": MC + "score", **{k: v for k, v in value.items() if k not in ("type", "scale")}}
            if str(factor) in ("1", "1.0", "1f", "1.0f", "1d", "1.0d"):
                return made if whole else {"type": MC + "from_int", "input": made}
            self.note("numbers: a score with a factor is a product (26.3)")
            made = {"type": MC + "mul", "inputs": [{"type": MC + "from_int", "input": made}, factor]}
            return {"type": MC + "from_float", "input": {"type": MC + "round", "input": made}} if whole else made
        if kind == "enchantment_level" and whole:
            return {"type": MC + "from_float", "input": {"type": MC + "round", "input": dict(value)}}
        return dict(value)

    def span(self, value):
        """From, to, or exactly: whole numbers."""
        if not self.at("26.3"):
            return value
        return {k: self.number(v, True) for k, v in value.items()} if isinstance(value, dict) and "type" not in value else self.number(value, True)

    # ------------------------------------------------------------ loot
    def modifier(self, value, top: bool = False):
        """What changes an item on its way: one step, or a list of steps."""
        new = self.at("26.3")
        if isinstance(value, list):
            steps = [self.modifier(v) for v in value]
            if top and new:
                self.note("a file with a list of item changes is a sequence (26.3)")
                return {"type": MC + "sequence", "functions": steps}
            return steps
        if not isinstance(value, dict):
            return value
        key = "function" if "function" in value else "type"
        kind, out = bare(value.get(key)), {k: v for k, v in value.items() if k not in (key, "conditions", "condition")}
        when = value.get("conditions", value.get("condition"))
        for k in ("functions", "modifier", "on_pass", "on_fail"):
            if k in out:
                out[k] = self.modifier(out[k])
        if "item_filter" in out:
            out["item_filter"] = self.item_test(out["item_filter"])
        if kind in ("set_components",) and "components" in out:
            out["components"] = self.components(out["components"])
        if kind == "copy_components":
            out |= {k: self.component_names(out[k]) for k in ("include", "exclude") if isinstance(out.get(k), list)}
        if kind == "toggle_tooltips" and isinstance(out.get("toggles"), dict):
            out["toggles"] = {n: v for k, v in out["toggles"].items() for n in self.component_names([k])}
        if kind == "set_contents" and isinstance(out.get("entries"), list):
            out["entries"] = [self.entry(e) for e in out["entries"]]
        if new:
            for k in ("count", "levels", "amplifier", "number_of_dyes"):
                if k in out:
                    out[k] = self.number(out[k], kind not in ("enchanted_count_increase", "looting_enchant"))
            if kind == "set_damage":
                out["damage"] = self.number(out.get("damage", 0), False)
            elif kind == "set_enchantments" and isinstance(out.get("enchantments"), dict):
                out["enchantments"] = {k: self.number(v, True) for k, v in out["enchantments"].items()}
            elif kind == "set_stew_effect" and isinstance(out.get("effects"), list):
                out["effects"] = [{**e, **({"duration": self.number(e["duration"], True)} if "duration" in e else {})} for e in out["effects"]]
            elif kind == "set_attributes" and isinstance(out.get("modifiers"), list):
                out["modifiers"] = [{**m, "amount": self.number(m.get("amount", 0), False)} for m in out["modifiers"]]
            elif kind == "limit_count":
                limit = out.get("limit", {})
                out["limit"] = {"min": limit, "max": limit} if not isinstance(limit, dict) else {k: self.number(v, True) for k, v in limit.items()}
            elif kind == "set_custom_model_data":
                for k, whole in (("floats", False), ("colors", True)):
                    if isinstance(out.get(k), dict) and isinstance(out[k].get("values"), list):
                        out[k] = {**out[k], "values": [v if isinstance(v, list) else self.number(v, whole) for v in out[k]["values"]]}
            elif kind == "set_loot_table" and "name" in out:
                out = {"loot_table_id": out["name"], **{k: v for k, v in out.items() if k == "seed"}}
            elif kind == "reference":
                return out.get("name")
        if kind == "set_instrument" and "options" in out:
            out["options"] = self.tags_in(out["options"], "instrument")
        if when is not None and when != []:
            when = self.condition(when)
        else:
            when = None
        if new and key == "function":
            self.note("item changes: function is called type, conditions is condition (26.3)")
        made = {("type" if new else key): MC + kind if new else value.get(key), **out, **({("condition" if new else "conditions" if "conditions" in value else "condition"): when} if when is not None else {})}
        if new and kind == "exploration_map":
            goal = made.get("destination", "#minecraft:on_treasure_maps")
            made["destination"] = self.tags_in(goal if str(goal).startswith("#") else "#" + full(goal), "worldgen/structure")
            made.pop("map_color", None)
            self.note("treasure maps: the empty map is turned into a drawn one first (26.3)")
            return {"type": MC + "sequence", "functions": [{"type": MC + "set_item", "item": MC + "filled_map"}, made]}
        return made

    def entry(self, value):
        """One line of a loot table."""
        if not isinstance(value, dict):
            return value
        out, new = {}, self.at("26.3")
        kind = bare(value.get("type"))
        for k, v in value.items():
            if k == "conditions":
                if v:
                    out["condition" if new else k] = self.condition(v)
            elif k == "functions":
                if v:
                    out["modifier" if new else k] = self.modifier(v)
            elif k == "children":
                out[k] = [self.entry(e) for e in v]
            elif k == "name" and kind == "tag" and new:
                out["items"] = "#" + self.tag(v, "item")
                self.note("loot: a tag is written with # in items (26.3)")
            elif k == "value" and kind == "loot_table" and isinstance(v, dict):
                out[k] = self.table(v)
            elif k in ("condition", "modifier"):
                out[k] = self.condition(v) if k == "condition" else self.modifier(v)
            else:
                out[k] = v
        if new and ("conditions" in value or "functions" in value):
            self.note("loot: conditions is called condition, functions is modifier (26.3)")
        return out

    def table(self, value):
        """A loot table."""
        if not isinstance(value, dict):
            return value
        out, new = {}, self.at("26.3")
        for k, v in value.items():
            if k == "pools" and isinstance(v, list):
                out[k] = []
                for pool in v:
                    made = self.entry({a: b for a, b in pool.items() if a != "entries"})
                    for a, whole in (("rolls", True), ("bonus_rolls", False)):
                        if a in made:
                            made[a] = self.number(made[a], whole)
                    out[k].append({**made, "entries": [self.entry(e) for e in pool.get("entries", [])]})
            elif k == "functions":
                if v:
                    out["modifier" if new else k] = self.modifier(v)
            else:
                out[k] = v
        return out

    # ------------------------------------------------------------ whole files
    def advancement(self, value):
        value = dict(value)
        shown = value.get("display")
        if isinstance(shown, dict):
            shown = {k: self.stack(v) if k == "icon" else v for k, v in shown.items()}
            if self.at("26.3"):
                if "parent" not in value and "background" not in shown:
                    shown["background"] = MC + "gui/advancements/backgrounds/stone"
                    self.note("the first advancement of a page needs a background (26.3)")
                elif "parent" in value and "background" in shown:
                    del shown["background"]
                    self.note("only the first advancement of a page has a background (26.3)")
            value["display"] = shown
        criteria = {}
        for name, criterion in value.get("criteria", {}).items():
            asked, trigger = criterion.get("conditions"), bare(criterion.get("trigger"))
            if isinstance(asked, dict):
                criterion = {**criterion, "conditions": self.trigger(trigger, asked)}
            criteria[name] = criterion
        return {**value, "criteria": criteria} if "criteria" in value else value

    def trigger(self, trigger: str, asked: dict) -> dict:
        out, new = {}, self.at("26.3")

        def who(v):
            """An entity: a short description, or full conditions. Since 26.3 only the second form is read."""
            if isinstance(v, list):
                return self.condition(v)
            if isinstance(v, dict) and ("condition" in v or bare(v.get("type")) in ("entity_properties", "all_of", "any_of", "inverted")):
                return self.condition(v)
            if isinstance(v, dict) and new:
                self.note("advancements: an entity is described by entity_properties (26.3)")
                return {"type": MC + "entity_properties", "entity": "this", "predicate": self.entity(v)}
            return self.entity(v)
        for k, v in asked.items():
            if k == "victims" and isinstance(v, list):
                v = [who(x) for x in v]
            elif k in ENTITIES:
                v = who(v)
            elif k == "location" and isinstance(v, list):
                v = self.condition(v)
            elif k == "damage":
                v = self.hit(v)
            elif k == "killing_blow":
                v = self.damage(v)
            elif k in ("item", "rod", "fired_from_weapon"):
                v = self.item_test(v)
            elif k in ("items", "ingredients") and isinstance(v, list):
                v = [self.item_test(x) for x in v]
            elif k == "start_position":
                v = self.location(v)
            elif k == "potion" and trigger == "brewed_potion" and new:
                v = {"potions": v}
            if new and trigger in RENAMED_FIELDS and k == RENAMED_FIELDS[trigger][0]:
                self.note(f"advancements: {k} is called {RENAMED_FIELDS[trigger][1]} (26.3)")
                k = RENAMED_FIELDS[trigger][1]
            out[k] = v
        return out

    def enchantment(self, value):
        """An enchantment: conditions, blocks, sounds and particles inside its effects."""
        if isinstance(value, list):
            return [self.enchantment(v) for v in value]
        if not isinstance(value, dict):
            return value
        out = {}
        for k, v in value.items():
            if k == "requirements":
                out[k] = self.condition(v)
            elif k == "block_state":
                out[k] = self.provider(v)
            elif k in ("supported_items", "primary_items"):
                out[k] = self.tags_in(v, "item")
            else:
                out[k] = self.enchantment(v)
        return out

    def recipe(self, value):
        value = dict(value)
        kind = bare(value.get("type"))
        if isinstance(value.get("result"), dict):
            value["result"] = self.stack(value["result"])
        for k in ("ingredient", "ingredients", "key", "base", "addition", "template", "input", "material"):
            if k in value:
                value[k] = self.tags_in(value[k], "item")
        if self.at("26.1") and kind in SPECIAL and set(value) <= {"type", "category"}:
            self.note("special recipes that the game has itself are left out, their form changed (26.1)")
            return None
        if self.at("26.3") and kind in ("smelting", "campfire_cooking", "smoking", "blasting"):
            fast = kind in ("smoking", "blasting")
            value["cookingtime"] = value.get("cookingtime", 200 if kind == "smelting" else 100) * (2 if fast else 1)
            self.note("recipes: the time of smoker and blast furnace counts double, and is always written (26.3)")
        return value

    def attributes(self, value):
        """Environment attributes of a dimension, a biome or a timeline."""
        if not isinstance(value, dict):
            return value
        out = {}
        for k, v in value.items():
            if self.at("26.3") and bare(k) == "gameplay/bed_rule":
                def rule(x):
                    return {("destroy_on_use" if a == "explodes" else a): rule(b) for a, b in x.items()} if isinstance(x, dict) else [rule(b) for b in x] if isinstance(x, list) else x
                v = rule(v)
            out[k] = v
        return out

    def spawns(self, value):
        """Which creatures appear: 26.3 writes one number or a range instead of two fields."""
        if isinstance(value, list):
            return [self.spawns(v) for v in value]
        if isinstance(value, dict):
            if "minCount" in value and "maxCount" in value:
                low, high = value["minCount"], value["maxCount"]
                return {**{k: v for k, v in value.items() if k not in ("minCount", "maxCount")}, "count": low if low == high else {"type": MC + "uniform", "min_inclusive": low, "max_inclusive": high}}
            return {k: self.spawns(v) for k, v in value.items()}
        return value

    def biome(self, value):
        value = {k: self.attributes(v) if k == "attributes" else v for k, v in value.items()}
        if self.at("26.3"):
            has = {k: value.pop(k) for k in ("spawners", "spawn_costs", "creature_spawn_probability") if k in value}
            if has:
                attributes = dict(value.get("attributes", {}))
                attributes[MC + "gameplay/natural_mob_spawns"] = {"spawns_by_category": {k: self.spawns(v) for k, v in has.get("spawners", {}).items() if v}, "spawn_costs": has.get("spawn_costs", {})}
                if "creature_spawn_probability" in has:
                    attributes[MC + "gameplay/creature_world_gen_spawn_probability"] = has["creature_spawn_probability"]
                value["attributes"] = attributes
                self.note("biomes: the creatures that appear are an attribute (26.3)")
        return value

    def dimension_type(self, value, name: str):
        value = {k: self.attributes(v) if k == "attributes" else self.tags_in(v, "block") if k == "infiniburn" else v for k, v in value.items()}
        if self.at("26.1"):
            value.setdefault("has_ender_dragon_fight", name == MC + "the_end")
            value.setdefault("default_clock", MC + "overworld")
            self.note("dimensions: clock and dragon fight are named (26.1)")
        return value

    def timeline(self, value, name: str):
        value = {k: self.attributes(v) if k == "tracks" else v for k, v in value.items()}
        if self.at("26.1"):
            value = {"clock": MC + "overworld", **value}
            if name == MC + "day" and "time_markers" not in value:      # it replaces the day of the game: without these words /time set day and sleeping no longer work
                spoken = {"day": 1000, "midnight": 18000, "night": 13000, "noon": 6000}
                value["time_markers"] = {**{MC + k: {"show_in_commands": True, "ticks": v} for k, v in spoken.items()}, MC + "roll_village_siege": 18000, MC + "wake_up_from_sleep": 0}
            self.note("timelines name their clock (26.1)")
        return value

    def trim_material(self, value, space: str):
        if not (self.at("26.3") and "asset_name" in value):
            return value
        value = dict(value)
        name = value.pop("asset_name")
        worn = value.pop("override_armor_assets", None)
        self.note("trim materials name their palette (26.3)")
        if worn:
            self.ask("trim", "This trim material has its own colours on some armours; since 26.3 the resource pack says that.", 'Add "trim_overrides" to the equipment file of that armour in the resource pack.')
        return {"palette_id": f"{space}:trim/{name}", **value}

    def picture(self, name):
        """The id of a picture of the game, for example minecraft:entity/cat/all_black."""
        if isinstance(name, str) and name.partition(":")[0] in ("minecraft", name):
            for version, names in changes()["pictures"].items():
                if self.at(version) and bare(name) in names:
                    self.note(f"pictures of the game that have a new name ({version})")
                    name = MC + names[bare(name)]
        return name

    def variant(self, kind: str, value):
        """A kind of cat, wolf, cow ... 26.1 renamed the pictures and gave the young ones their own."""
        animal = kind.removesuffix("_variant")
        own = {"cat": "cat_tabby", "chicken": "chicken_temperate", "cow": "cow_temperate", "pig": "pig_temperate"}
        out = {k: {a: self.picture(b) for a, b in v.items()} if k == "assets" and isinstance(v, dict) else self.picture(v) if k == "asset_id" else v for k, v in value.items()}
        if not self.at("26.1"):
            return out
        if animal in own and "baby_asset_id" not in out:
            of_game = out.get("asset_id") in {MC + n for n in changes()["pictures"]["26.1"].values()}
            out["baby_asset_id"] = out["asset_id"] + "_baby" if of_game else f"{MC}entity/{animal}/{own[animal]}_baby"
        elif animal == "wolf" and "baby_assets" not in out:
            of_game = all(str(v).startswith(MC) for v in out.get("assets", {}).values())
            out["baby_assets"] = {k: v + "_baby" if of_game else MC + "entity/wolf/wolf" + {"wild": "", "tame": "_tame", "angry": "_angry"}.get(k, "") + "_baby" for k, v in out.get("assets", {}).items()}
        else:
            return out
        self.note("young animals have a picture of their own (26.1)")
        if not of_game:
            self.ask("young", f"Since 26.1 a young {animal} has a picture of its own with another layout. It now looks like the usual one of the game.",
                     "Draw one, starting from the picture of the young animal in the game, and name it in this file.")
        return out

    def world(self, value, inside: str = ""):
        """Files that shape the land: block states, creatures and providers inside them."""
        if isinstance(value, list):
            return [self.world(v, inside) for v in value]
        if not isinstance(value, dict):
            return self.tags_in(value) if isinstance(value, str) else value
        if set(value) <= {"Name", "Properties"} and isinstance(value.get("Name"), str):
            return self.state(value)
        if self.at("26.3"):
            if "minCount" in value and "maxCount" in value:
                return self.spawns(value)
            if isinstance(value.get("config"), dict) and "type" in value:
                self.note("features and carvers: config is gone, its fields stand beside type (26.3)")
                value = {**{k: v for k, v in value.items() if k != "config"}, **value["config"]}
            kind = bare(value.get("type"))
            if kind in PROVIDERS:
                value = {**value, "type": MC + PROVIDERS[kind]}
        return {k: self.world(v, k) for k, v in value.items()}

    def json_file(self, path: str, value):
        """One JSON file of a data pack; path is data/NAMESPACE/REGISTRY/.../name.json."""
        parts = path.split("/")
        space, rest = parts[1], "/".join(parts[2:])
        name = f"{space}:{rest.partition('/')[2].removesuffix('.json')}"

        def of(registry):
            return rest.startswith(registry + "/")
        if of("predicate"):
            return self.condition(value)
        if of("item_modifier"):
            return self.modifier(value, True)
        if of("loot_table"):
            return self.table(value)
        if of("advancement"):
            return self.advancement(value)
        if of("recipe"):
            return self.recipe(value)
        if of("enchantment"):
            return self.enchantment(value)
        if of("dimension_type"):
            return self.dimension_type(value, name)
        if of("timeline"):
            return self.timeline(value, name)
        if of("trim_material"):
            return self.trim_material(value, space)
        if of("worldgen/biome"):
            return self.biome(value)
        if re.match(r"(?:cat|chicken|cow|pig|frog|wolf|zombie_nautilus)_variant/", rest):
            return self.variant(rest.partition("/")[0], value)
        if of("wolf_sound_variant") and self.at("26.1") and "adult_sounds" not in value:
            self.note("wolves: grown up and young ones have their own sounds (26.1)")
            young = {k: MC + "entity.baby_wolf." + k.removesuffix("_sound") for k in ("ambient_sound", "death_sound", "growl_sound", "hurt_sound", "pant_sound", "step_sound", "whine_sound")}
            return {"adult_sounds": {**value, "step_sound": MC + "entity.wolf.step"}, "baby_sounds": young}
        if of("tags") and isinstance(value.get("values"), list):
            kind = rest.removeprefix("tags/").rpartition("/")[0]
            kind = next((k for k in ("worldgen/structure", "worldgen/biome", "block", "item", "entity_type", "fluid") if kind == k or kind.startswith(k + "/")), kind)
            return {**value, "values": [{**v, "id": self.tags_in(v["id"], kind)} if isinstance(v, dict) and "id" in v else self.tags_in(v, kind) for v in value["values"]]}
        if of("worldgen") or of("structure") or of("chat_type"):
            for registry, what in LAND.items():
                if of(registry) and self.at("26.3"):
                    self.ask("land", f"This file describes {what}. Its form is another one since 26.3, so it stays as it is and the server may refuse it.",
                             "Get the version of this pack for the new Minecraft from its author, or write the file again from the one the new game uses.")
            return self.world(value)
        if of("dialog") or of("trial_spawner"):
            return self.nbt(value)
        return value

    # ------------------------------------------------------------ commands
    def slot(self, name: str) -> str:
        found = re.fullmatch(r"(?:villager|piglin)\.(\d+|\*)", name)
        if found and self.at("26.1"):
            self.note("the bag of villagers and piglins is mob.inventory (26.1)")
            return f"mob.inventory.{found[1]}"
        return name

    def blob(self, text: str, change) -> str:
        """A piece of SNBT, changed by a rule. Stays letter by letter when the rule changes nothing or a macro makes it unreadable."""
        try:
            value, end = read_snbt(text)
        except (SnbtError, IndexError):
            if re.search(r"block_state|swing_animation|function:|condition:|type_specific|intentionally_empty", text):
                self.ask("macro", "A value filled in by a macro makes this line unreadable for the translation, and it names something that changed.", "Compare the line with chapter 5 of references/moving-between-versions.md.")
            return text
        if end != len(text):
            return text
        new = change(value)
        return text if new == value else write_snbt(new)

    def bracket(self, text: str) -> str:
        """[component=value,!other|third~{...}] behind an item, or [facing=north] behind a block."""
        out, i = ["["], 1
        while i < len(text) - 1:
            end = min(skip(text, i, ",|"), len(text) - 1)
            piece, sign = text[i:end], text[end:end + 1] if end < len(text) - 1 else ""
            found = re.match(r"(\s*!?)([a-z0-9_.:/-]+)\s*([=~]?)(.*)$", piece, re.S)
            if found and bare(found[2]) in ("swing_animation", "map_color", "pot_decorations", "potion_contents", "provides_trim_material", "container", "bundle_contents", "charged_projectiles", "use_remainder", "entity_data",
                                            "block_entity_data", "bucket_entity_data", "tooltip_display", "consumable", "equippable", "break_sound", "death_protection"):
                made: list[str] = []
                if found[4].strip():
                    try:
                        value, stop = read_snbt(found[4])
                        pairs = self.component(found[2], value, found[3] == "~") if stop == len(found[4].rstrip()) else [(found[2], value)]
                        made = [piece] if pairs == [(found[2], value)] else [f"{found[1]}{n}{found[3]}{write_snbt(v)}" for n, v in pairs]
                    except SnbtError:
                        made = [piece]
                else:
                    made = [found[1] + n for n, _ in self.component(found[2], Word(""))] if self.at("26.3") and bare(found[2]) in ("swing_animation", "map_color") else [piece]
                piece = ",".join(made)
                if not made:                                            # the component is gone, and one comma with it
                    i = end + 1
                    if not sign and len(out) > 1:
                        out[-1] = out[-1].rstrip(",")
                    continue
            out.append(piece + sign)
            i = end + 1
        return "".join(out) + "]"

    def selector(self, text: str) -> str:
        """@e[type=...,nbt={...}]"""
        start = text.index("[")
        out, i = [], start + 1
        while i < len(text) - 1:
            end = min(skip(text, i, ","), len(text) - 1)
            key, sign, value = text[i:end].partition("=")
            if key.strip() == "nbt":
                lead = "!" if value.startswith("!") else ""
                value = lead + self.blob(value[len(lead):], self.nbt)
            elif key.strip() == "type" and value.lstrip("!").startswith("#"):
                lead = value[:value.index("#") + 1]
                value = lead + self.tag(value[len(lead):], "entity_type")
            out.append(key + sign + value)
            i = end + 1
        return text[:start + 1] + ",".join(out) + "]" if len(text) > start + 2 else text

    def command(self, line: str) -> str:
        """One line of a function."""
        plain = line.strip()
        if not plain or plain[0] == "#":
            return line
        lead = line[:len(line) - len(line.lstrip())]
        if plain[0] == "$":
            lead, plain = lead + "$", plain[1:]
        words, i = [], 0
        while i < len(plain):
            end = skip(plain, i, " ")
            words.append(plain[i:end])
            i = end + 1
        out, head = [], 0                                               # head: where the present command begins, behind the last "run"
        for n, word in enumerate(words):
            before = words[head:n]
            if n == head and word in ("say", "me", "tell", "msg", "w", "teammsg", "tm"):
                out += words[n:]
                break
            out.append(self.word(word, before))
            if word == "run" and before:
                head = n + 1
        made = " ".join(out)
        if self.at("26.1") and "time " in made:
            made = self.time(made)
        return lead + made if made != plain else line

    def time(self, text: str) -> str:
        """Since 26.1 every world can have its own clock; the old command always meant the one clock of the overworld."""
        old, clock = text, "time of minecraft:overworld "
        text = re.sub(r"(^|run )time query daytime\b", rf"\1{clock}query minecraft:day", text)
        text = re.sub(r"(^|run )time query day\b", rf"\1{clock}query minecraft:day repetition", text)
        text = re.sub(r"(^|run )time (set|add) ", rf"\1{clock}\2 ", text)
        if text != old:
            self.note("the command time names the clock of the overworld (26.1)")
        return text

    def word(self, word: str, before: list[str]) -> str:
        """One argument. before = the words of this command so far."""
        head, last = (bare(before[0]), before[-1]) if before else ("", "")
        if not before or not word:
            return word
        if word[0] == "@" and "[" in word and word.endswith("]"):
            return self.selector(word)
        if head in ("function", "scoreboard", "tag", "schedule", "trigger", "return") and word[0] != "{":
            return word
        if word[0] in "{[" and word[-1] in "}]":
            if last == "predicate":
                return self.blob(word, self.condition)
            if head == "item" and "modify" in before:
                return self.blob(word, self.modifier)
            if head == "loot" and last == "loot":
                return self.blob(word, self.table)
            if head == "function":
                return word                                             # arguments of a macro: the pack's own words
            if last == "value":                                         # data modify entity X PATH set value {...}
                key = re.split(r"[.\[]", re.sub(r"\[[^\]]*\]$", "", before[-3] if len(before) > 2 and before[-2] in ("set", "merge", "append", "prepend") else before[-4] if len(before) > 3 else ""))[-1].strip('"')
                if key == "components":
                    return self.blob(word, self.components)
                return self.blob(word, lambda v: self.nbt(v, key))
            return self.blob(word, self.nbt)
        if head == "data" and not (last == "value" or len(before) > 1 and before[1] == "merge") or last in ("storage", "entity", "from", "string") and head in ("data", "execute"):
            return self.path(word)
        found = re.match(r"#?[a-z0-9_.:/-]+(?=[\[{])", word)
        if found:
            name, rest = found[0], word[found.end():]
            end = skip(rest, 1, "]") if rest[0] == "[" else 0
            props, tail = (rest[:end + 1], rest[end + 1:]) if rest[0] == "[" else ("", rest)
            if rest[0] == "[" and rest[end:end + 1] != "]":
                return word
            name = self.name(name, before)
            if props:
                props = self.bracket(props)
                if props == "[]" and rest[:2] != "[]":
                    props = ""
            if tail.startswith("{"):
                tail = self.blob(tail, self.nbt)
            if self.at("26.1") and head in ("setblock", "fill") and ROTATED.match(name) and "rotation=" not in props and (head == "setblock" and len(before) == 4 or head == "fill" and len(before) == 7):
                props = "[rotation=0" + ("," + props[1:] if props not in ("", "[]") else "]")
                self.note("signs and banners: direction written down, its default changed (26.1)")
            return name + props + tail
        if self.at("26.1") and ROTATED.match(word) and (head == "setblock" and len(before) == 4 or head == "fill" and len(before) == 7):
            self.note("signs and banners: direction written down, its default changed (26.1)")
            return word + "[rotation=0]"
        if head == "team" and last == "color":
            return word.lower()
        return self.slot(self.name(word, before)) if head in ("item", "execute", "loot") else self.name(word, before)

    def name(self, word: str, before: list[str]) -> str:
        if word.startswith("#"):
            head = bare(before[0])
            things = head in ("give", "clear", "item") or "items" in before
            new = self.tag(word[1:], "item" if things else "block" if head in ("fill", "clone") or "block" in before else "")
            if things and bare(word[1:]) == "dirt" and self.at("26.1"):
                self.ask("dirt", "The item tag #minecraft:dirt holds only the three kinds of dirt since 26.1; grass, podzol, mycelium, mud and moss are no longer in it.", "Name the missing blocks in a tag of your own and use that.")
            return "#" + new
        if self.at("26.4") and bare(before[0]) == "particle" and bare(word) == "item_snowball":
            self.note("the particle item_snowball is the particle item with a snowball (26.4)")
            return "minecraft:item{item:\"minecraft:snowball\"}"
        return word

    def path(self, word: str) -> str:
        """A path into data: the renamed fields of blocks and components."""
        old = word
        if self.at("26.3"):
            word = re.sub(r"(\b(?:%s))\.Name\b" % "|".join(STATE_KEYS), r"\1.id", word)
            word = re.sub(r"(\b(?:%s))\.Properties\b" % "|".join(STATE_KEYS), r"\1.properties", word)
            if "swing_animation" in word:
                self.ask("animation", "This line reads or writes the component swing_animation, which is two components since 26.3.", "Write the line twice, for attack_animation and for interact_animation.")
        if word != old:
            self.note("blocks: Name and Properties are called id and properties (26.3)")
        return word

    def function(self, text: str) -> str:
        """A whole .mcfunction file. A backslash at the end of a line continues it."""
        out, lines, i = [], text.split("\n"), 0
        while i < len(lines):
            self.line = i + 1
            line = lines[i]
            if line.rstrip("\r").endswith("\\") and not line.lstrip().startswith("#"):
                joined, end = line.rstrip("\r")[:-1], i
                while end + 1 < len(lines):
                    end += 1
                    more = lines[end].rstrip("\r")
                    joined += more.lstrip().removesuffix("\\")
                    if not more.endswith("\\"):
                        break
                new = self.command(joined)
                out += lines[i:end + 1] if new == joined else [new]
                i = end + 1
                continue
            tail = "\r" if line.endswith("\r") else ""
            out.append(self.command(line.removesuffix("\r")) + tail)
            i += 1
        self.line = 0
        return "\n".join(out)


# ================================================================ resource packs
# Since 26.1 the item file says how a built-in shape is turned; before, the game did it by itself.
TURNED = {"shulker_box": ([.5, 1.4995, .5], [1, 0, 0, 0], [.9995, .9995, .9995]), "banner": ([.5, 0, .5], [0, 0, 0, 1], [.6666667, -.6666667, -.6666667]), "head": ([.5, 0, .5], [1, 0, 0, 0], [1, 1, 1]),
          "player_head": ([.5, 0, .5], [1, 0, 0, 0], [1, 1, 1]), "conduit": ([.5, .5, .5], [0, 0, 0, 1], [1, 1, 1]), "shield": ([0, 0, 0], [0, 0, 0, 1], [1, -1, -1]), "trident": ([0, 0, 0], [0, 0, 0, 1], [1, -1, -1]),
          "copper_golem_statue": ([.5, 1.5, .5], [0, 0, 0, 1], [1, -1, -1])}
PALETTES = "trims/color_palettes/"


class Look(Port):
    """The rules for resource packs. Shaders are the work of shader_port.py; animals, items, models, armour, letters and sounds are done here."""

    def files(self, files: dict[str, bytes]) -> dict[str, bytes]:
        self.all, out = files, {}
        self.on_blocks = self.block_models(files) if self.at("26.3") else set()
        for path, body in files.items():
            self.file = path
            if path.startswith("assets/") and "/shaders/" not in path:
                for name, new in self.asset(path, body).items():
                    out.setdefault(name, new)
            elif not path.startswith("assets/"):
                out[path] = body
        self.file = ""
        return {**out, **self.shaders(files)}

    def shaders(self, files: dict[str, bytes]) -> dict[str, bytes]:
        """Shader files in the language of the new version. Without a translation they are left out: one old file would switch off every pack of the player."""
        old = {p: b for p, b in files.items() if "/shaders/" in p and p.startswith("assets/")}
        if not old or self.start == self.target:
            return old
        target = mc_versions.last_of(mc_versions.forms()[self.target])
        try:
            import shader_port
            if target in shader_port.GAMES and any(p.endswith("/core-shader-kit.json") for p in files) and self.start == mc_versions.forms().index(FIRST):
                new = shader_port.port(files, target)
                self.note(f"shaders are written in the language of {target}")
                lost = shader_port.left_out(files)
                if lost:
                    self.ask("shader", f"{', '.join(lost)}: scenery shaders of this pack, written for 1.21.11, are left out for {target}. The game rebuilt these programs. Everything else of the pack works.",
                             "Nothing to do if the ordinary look of land and stars is fine there; else the scenery shader has to be written again for the new version.")
                return new
        except ImportError:
            pass
        except Exception as error:                                      # noqa: BLE001  a shader that the kit cannot translate must not stop the rest
            self.ask("shader", f"The shaders of this pack could not be translated for {target} ({error}), so the pack goes there without them.", "Build the effects again with core_shader_kit.py, then translate the pack again.")
            return {}
        self.file = sorted(old)[0]
        made = any(p.endswith("/core-shader-kit.json") for p in files)
        self.ask("shader", f"The {len(old)} shader files of this pack are left out for {target}" + (": the kit writes its effects for 1.21.11, 26.3 and 26.4.1." if made else ", because they were not made by the kit and nobody can translate them blindly. One old shader would switch off every pack of the player."),
                 "Nothing to do; menus and items work, the drawn effects are missing there." if made else "Get the pack's version for the new Minecraft from its author, or build the effect again with core_shader_kit.py.")
        self.file = ""
        return {}

    @staticmethod
    def block_models(files: dict[str, bytes]) -> set[str]:
        """Models that stand in the world as blocks: named by a block state file, or parents of those."""
        names, todo = set(), []
        for path, body in files.items():
            if "/blockstates/" in path and path.endswith(".json"):
                todo += re.findall(r'"model"\s*:\s*"([^"]+)"', body.decode("utf-8", "replace"))
        while todo:
            space, _, name = full(todo.pop()).partition(":")
            path = f"assets/{space}/models/{name}.json"
            if path in files and path not in names:
                names.add(path)
                todo += re.findall(r'"parent"\s*:\s*"([^"]+)"', files[path].decode("utf-8", "replace"))
        return names

    # ------------------------------------------------------------ one file
    def asset(self, path: str, body: bytes) -> dict[str, bytes]:
        space, _, rest = path.removeprefix("assets/").partition("/")
        if space == "minecraft":
            gone = next(((v, names) for v, names in changes()["gone"].items() if self.at(v) and rest in names), None)
            if gone:
                return self.vanished(path, rest, body, gone[0])
            found = re.fullmatch(r"textures/(.+?)(\.png(?:\.mcmeta)?)", rest)
            if found:
                name = bare(self.picture(found[1]))
                if self.at("26.3") and name.startswith(PALETTES):
                    name = "palettes/" + self.palette(MC + name).partition(":")[2]
                    self.note("colours of armour trims lie in textures/palettes (26.3)")
                return {f"assets/minecraft/textures/{name}{found[2]}": body}
            if rest.startswith("lang/") and self.at("26.4") and (words := re.findall(rb'"(menu\.custom_(?:options|screen_info)[^"]*)"', body)):
                self.ask("words", f"Since 26.4 a resource pack can no longer change the words {', '.join(sorted({w.decode() for w in words}))}; the game shows its own there.", "Nothing breaks. Do not build on these words.")
        if rest.startswith("atlases/") and rest.endswith(".json"):
            return self.atlas(path, body)
        if rest.endswith(".json") and rest.split("/")[0] in ("items", "models", "font", "equipment"):
            new = json_text(body, getattr(self, {"items": "item", "models": "model", "font": "font", "equipment": "worn"}[rest.split("/")[0]]), self)
            return {path: new}
        return {path: body}

    def vanished(self, path: str, rest: str, body: bytes, version: str) -> dict[str, bytes]:
        """A file that replaces one the game no longer has."""
        if rest == "atlases/armor_trims.json":
            return self.trims(json.loads(body.decode("utf-8-sig")))
        what = ("beds" if "bed" in rest else "signs" if "sign" in rest else "rabbits" if "rabbit" in rest else "")
        if what:
            self.file = f"assets/minecraft/ ({what})"
            self.ask(what, f"This pack repaints {what}. Since {version} the game draws them " + ("with pictures of another layout" if what == "rabbits" else "as ordinary blocks with other pictures") + ", so the new ones look like those of the game.",
                     f"Draw them again, starting from the pictures of {version}.")
            self.file = path
        else:
            self.ask("gone", f"The game has no such file since {version}, so this one has no effect.", "Look at the place in the game and replace what is used there now.")
        return {}

    def item(self, value):
        """An item definition, assets/NAMESPACE/items/NAME.json."""
        if isinstance(value, list):
            return [self.item(v) for v in value]
        if not isinstance(value, dict):
            return value
        out = {k: self.item(v) for k, v in value.items()}
        kind = bare(value.get("type"))
        if kind == "special" and self.at("26.1") and isinstance(value.get("model"), dict):
            shape = bare(value["model"].get("type"))
            if shape in TURNED and "transformation" not in out:
                move, turn, size = TURNED[shape]
                out["transformation"] = {"translation": move, "left_rotation": turn, "scale": size, "right_rotation": [0, 0, 0, 1]}
                self.note("items: how a built-in shape is turned stands in the item file (26.1)")
            if shape == "shulker_box" and "orientation" in out["model"]:
                out["model"] = {k: v for k, v in out["model"].items() if k != "orientation"}
        if kind == "special" and self.at("26.2") and isinstance(value.get("model"), dict) and (shape := bare(value["model"].get("type"))) in ("bed", "standing_sign", "hanging_sign"):
            self.ask("shape", f"This item shows the built-in shape {shape}, which is gone since 26.2.", "Use the model of the block instead, for example minecraft:block/oak_sign.")
            return {"type": MC + "model", "model": value.get("base", MC + "block/air")}
        if kind == "map_color" and self.at("26.3") and "default" in value:
            self.note("items: the tint of maps is gone, its usual colour is used (26.3)")
            return {"type": MC + "constant", "value": value["default"]}
        return out

    def model(self, value):
        """A model. Parents and pictures of the game that have another name; light on blocks."""
        if not isinstance(value, dict):
            return value
        value = dict(value)
        if isinstance(value.get("textures"), dict):
            value["textures"] = {k: self.picture(v) if isinstance(v, str) and not v.startswith("#") else v for k, v in value["textures"].items()}
        parent = bare(value.get("parent")) if str(value.get("parent", "")).partition(":")[0] in ("minecraft", value.get("parent")) else ""
        if parent == "block/cube_top" and self.at("26.4"):
            value["parent"] = MC + "block/cube"
            value["textures"] = {"particle": "#side", "down": "#side", "up": "#top", **{side: "#side" for side in ("north", "south", "east", "west")}, **value.get("textures", {})}
            self.note("models: block/cube_top is gone, block/cube does the same (26.4)")
        elif parent and (version := next((v for v, names in changes()["gone"].items() if self.at(v) and f"models/{parent}.json" in names), None)):
            self.ask("parent", f"This model is built on minecraft:{parent}, which the game no longer has since {version}.", "Give it another parent, or copy the boxes into this file.")
        if self.file in self.on_blocks and isinstance(value.get("elements"), list) and any(isinstance(e, dict) and "shade" in e for e in value["elements"]):
            value["elements"] = [{**{k: v for k, v in e.items() if k != "shade"}, **({"shade_direction_override": "up"} if e.get("shade") is False else {})} if isinstance(e, dict) else e for e in value["elements"]]
            self.note("blocks: shade is called shade_direction_override (26.3)")       # models of items do not know the difference, so they stay
        return value

    def font(self, value):
        if isinstance(value, dict) and isinstance(value.get("providers"), list):
            return {**value, "providers": [{**p, "file": self.picture(p["file"].removesuffix(".png")) + ".png"} if isinstance(p, dict) and isinstance(p.get("file"), str) and p["file"].endswith(".png") else p for p in value["providers"]]}
        return value

    def worn(self, value):
        return value

    # ------------------------------------------------------------ atlases and the colours of trims
    def palette(self, name: str) -> str:
        """The id of a row of colours. It was a picture anywhere, now it lies in textures/palettes."""
        space, _, path = full(name).partition(":")
        if path == PALETTES + "trim_palette":
            return f"{space}:trim_base"
        return f"{space}:trim/{path.removeprefix(PALETTES)}" if path.startswith(PALETTES) else f"{space}:{path}"

    def copy_palette(self, name: str) -> dict[str, bytes]:
        """The picture of a palette at its new place; nothing for the ones of the game."""
        space, _, path = full(name).partition(":")
        there = self.all.get(f"assets/{space}/textures/{path}.png")
        new_space, _, new = self.palette(name).partition(":")
        return {f"assets/{new_space}/textures/palettes/{new}.png": there} if there else {}

    def atlas(self, path: str, body: bytes) -> dict[str, bytes]:
        more = {}

        def change(value):
            if not isinstance(value, dict) or not isinstance(value.get("sources"), list):
                return value
            sources = []
            for source in value["sources"]:
                source = {k: self.picture(v) if k in ("resource", "texture") else v for k, v in source.items()} if isinstance(source, dict) else source
                if self.at("26.3") and isinstance(source, dict) and bare(source.get("type")) == "paletted_permutations":
                    more.update(self.copy_palette(source["palette_key"]))
                    for name in source.get("permutations", {}).values():
                        more.update(self.copy_palette(name))
                    source = {**source, "palette_key": self.palette(source["palette_key"]), "permutations": {k: self.palette(v) for k, v in source.get("permutations", {}).items()}}
                    self.note("colours of armour trims lie in textures/palettes (26.3)")
                sources.append(source)
            return {**value, "sources": sources}
        return {path: json_text(body, change, self), **more}

    def trims(self, atlas: dict) -> dict[str, bytes]:
        """Trims on worn armour. The atlas armor_trims is gone since 26.3: the game takes the picture of the pattern itself and colours it."""
        out = {}
        for source in atlas.get("sources", []):
            kind = bare(source.get("type"))
            if kind == "paletted_permutations":
                key = source.get("palette_key", MC + PALETTES + "trim_palette")
                for name in (key, *source.get("permutations", {}).values()):
                    out.update(self.copy_palette(name))
                for name in source.get("textures", []):
                    space, _, path = full(name).partition(":")
                    if space != "minecraft" and f"assets/{space}/textures/{path}.png" in self.all:
                        out[f"assets/{space}/textures/{path}.png.mcmeta"] = (json.dumps({"palette": {"base_palette": self.palette(key)}}, indent=1) + "\n").encode()
                self.note("armour trims name their colours beside the picture (26.3)")
            elif kind == "single" and "/entity/" in str(source.get("resource")):
                out.update(self.still(source["resource"]))
        return out

    def still(self, name: str) -> dict[str, bytes]:
        """A finished trim picture, one per pattern and material: PATTERN_MATERIAL. It moved because atlases can play frames; the new way cannot."""
        space, _, path = full(name).partition(":")
        body = self.all.get(f"assets/{space}/textures/{path}.png")
        if not body:
            return {}
        plain = path.removesuffix("_" + space) if path.endswith("_" + space) else path.rpartition("_")[0]
        meta = self.all.get(f"assets/{space}/textures/{path}.png.mcmeta")
        try:
            moves = json.loads(meta.decode("utf-8-sig")).get("animation") if meta else None
        except ValueError:
            moves = None
        if moves is not None:
            self.file = f"assets/{space}/textures/{path.rpartition('/')[0]}/"
            self.ask("trim", "The light that wanders over this armour stands still since 26.3: worn trims are no longer drawn from an atlas, and only atlases play frames.", "Nothing to do. The line shines in one picture instead of forty.")
            body = one_picture(body, moves)
        return {f"assets/{space}/textures/{plain}.png": body} if body else {}


def one_picture(strip: bytes, moves: dict) -> bytes:
    """All frames of a strip laid over each other, the brightest pixel wins."""
    from PIL import Image
    image = Image.open(io.BytesIO(strip)).convert("RGBA")
    width, height = moves.get("width", image.width), moves.get("height", min(image.width, image.height))
    if "height" not in moves and "width" not in moves:
        height = image.width
    light = lambda p: p[3] * (p[0] + p[1] + p[2])                       # noqa: E731
    best = [bytes(4)] * (width * height)
    for top in range(0, image.height - height + 1, height):
        frame = image.crop((0, top, width, top + height)).tobytes()
        best = [max(pixel, frame[at * 4:at * 4 + 4], key=light) for at, pixel in enumerate(best)]
    out = io.BytesIO()
    Image.frombytes("RGBA", (width, height), b"".join(best)).save(out, "PNG", optimize=True)
    return out.getvalue()


# ================================================================ one pack
def port(files: dict[str, bytes], kind: str, target: str, start: str | None = None) -> tuple[dict[str, bytes], Port]:
    """The files of one pack in the form of another version, and what was done. pack.mcmeta then names exactly that form."""
    begin, guess = starts(files, kind)
    form = mc_versions.form(target)
    if form is None:
        raise PortError(f"{target} is older than {FIRST}. The translation goes forwards only.", f"Name a version from {FIRST} to {mc_versions.releases()[-1]}.")
    begin = start or begin
    if mc_versions.forms().index(begin) > mc_versions.forms().index(form):
        raise PortError(f"This pack was made for {begin}; it cannot be translated back to {target}.", "Get the older version of the pack from its author, or build it again for the older version.")
    rules = (Port if kind == "data" else Look)(begin, form)
    if guess:
        rules.ask("older", guess, "Look at the pack in the game, or build it again with the kit.")
    out = data_files(files, rules) if kind == "data" else rules.files(files)
    meta = json.loads(files["pack.mcmeta"].decode("utf-8-sig"))
    fresh = mc_versions.release(mc_versions.last_of(form))[kind]
    if begin != form:
        meta["pack"] = {**{k: v for k, v in meta.get("pack", {}).items() if k not in ("pack_format", "supported_formats")}, "min_format": lowest(form, kind), "max_format": fresh[0]}
        out["pack.mcmeta"] = (json.dumps(meta, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    return out, rules


def lowest(form: str, kind: str) -> list[int]:
    """The first format after the release before: snapshots of a version already have its form."""
    index = mc_versions.forms().index(form)
    return [mc_versions.release(mc_versions.last_of(mc_versions.forms()[index - 1]))[kind][0] + 1, 0] if index else list(mc_versions.release(form)[kind])


def bundle(files: dict[str, bytes], kind: str) -> tuple[dict[str, bytes], Port]:
    """One pack for every version from the one it was made for to the newest. What is the same everywhere lies where it always lay, so an old
    server finds its files unchanged; the folders from-26.3 and so on hold what is different from that version on."""
    begin, _ = starts(files, kind)
    forms = mc_versions.forms()[mc_versions.forms().index(begin):]
    if any(e for e in json.loads(files["pack.mcmeta"].decode("utf-8-sig")).get("overlays", {}).get("entries", [])):
        raise PortError("This pack already holds folders for several versions.", "Take the pack as it was before that, or translate it for one version: pack_port.py to 26.3 PACK")
    versions, rules, asked = [], None, {}
    for form in forms:
        made, rules_now = port(files, kind, form, begin)
        versions.append(made)
        name = mc_versions.last_of(form)
        for o in rules_now.open:                                        # the same thing for two versions is one sentence
            asked.setdefault((o["code"], o["file"], o["problem"].replace(f"for {name}", "for \0"), o["do"]), []).append(name)
        if rules:
            rules.done |= rules_now.done
        else:
            rules = rules_now
    rules.open = [{"code": code, "file": file, "problem": problem.replace("\0", " and ".join(names)), "do": do} for (code, file, problem, do), names in asked.items()]
    out, entries = {}, {}
    for path in sorted(set().union(*versions) - {"pack.mcmeta"}):
        runs: list[list] = []                                           # [first form, last form, content or None]
        for n, version in enumerate(versions):
            body = version.get(path)
            if runs and (runs[-1][2] == body or runs[-1][2] and body and path.endswith(".json") and same_json(runs[-1][2], body)):
                runs[-1][1] = n
            else:
                runs.append([n, n, body])
        ends = any(body is None for _, _, body in runs[1:])
        for n, (first, last, body) in enumerate(runs):
            if body is None:
                continue
            if first == 0 and not ends:
                out[path] = body
                continue
            closed = last < len(forms) - 1 and any(b is None for _, _, b in runs[n + 1:n + 2])
            folder = (f"until-{forms[last]}" if first == 0 else f"only-{forms[first]}-to-{forms[last]}") if closed else f"from-{forms[first]}"
            if first == 0 and not closed:
                folder = f"until-{forms[last]}"
                closed = True
            entries[folder] = (first, last if closed else None)
            out[f"{folder}/{path}"] = body
    meta = json.loads(files["pack.mcmeta"].decode("utf-8-sig"))
    if len(forms) > 1:
        low = mc_versions.formats(meta)[0]
        newest = mc_versions.release(mc_versions.releases()[-1])[kind]
        meta["pack"] = {**{k: v for k, v in meta["pack"].items() if k not in ("pack_format", "supported_formats")}, "min_format": low, "max_format": newest[0]}
        if entries:                                                     # a later folder lies over an earlier one
            meta["overlays"] = {"entries": [{"directory": folder, "min_format": lowest(forms[first], kind) if first else low,
                                             "max_format": OPEN_END if last is None else mc_versions.release(mc_versions.last_of(forms[last]))[kind][0]} for folder, (first, last) in sorted(entries.items(), key=lambda e: e[1][0])]}
        out["pack.mcmeta"] = (json.dumps(meta, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    else:
        out["pack.mcmeta"] = files["pack.mcmeta"]
    return out, rules


def view(files: dict[str, bytes], kind: str, version: str) -> dict[str, bytes]:
    """The files that one version finds in a pack with folders for versions."""
    meta = json.loads(files["pack.mcmeta"].decode("utf-8-sig"))
    entries = meta.get("overlays", {}).get("entries", [])
    names = {e["directory"] for e in entries}
    out = {p: b for p, b in files.items() if p.split("/", 1)[0] not in names}
    for e in entries:
        low, high = mc_versions.formats({"pack": {k: v for k, v in e.items() if k in ("min_format", "max_format")} or {"supported_formats": e.get("formats", 0)}})
        if low <= mc_versions.release(version)[kind] <= high:
            out.update({p.split("/", 1)[1]: b for p, b in files.items() if p.startswith(e["directory"] + "/")})
    return out


def same_json(a: bytes, b: bytes) -> bool:
    try:
        return json.loads(a) == json.loads(b)
    except ValueError:
        return False


class PortError(ValueError):
    """Cannot be done; problem and what to do instead."""

    def __init__(self, problem: str, do: str):
        super().__init__(problem)
        self.problem, self.do = problem, do


def starts(files: dict[str, bytes], kind: str) -> tuple[str, str | None]:
    """(version whose form the pack has, a sentence when that is a guess)."""
    low, high = mc_versions.formats(json.loads(files["pack.mcmeta"].decode("utf-8-sig")))
    first = mc_versions.by_format(kind, *low) or mc_versions.releases()[-1]
    if mc_versions.order(first) < mc_versions.order(FIRST):
        return FIRST, f"The pack was made for {first}. The translation begins at {FIRST}, so what changed between the two stays as it is."
    return mc_versions.form(first), None


READS = re.compile(r"""(?<![\w"])("?)nbt\1\s*:\s*(["'])((?:(?!\2)[^\\]|\\.)+)\2""")


def objects(text: str) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """(every {...} of a text, every quoted piece), as places. Works on JSON, on the notation of commands and on lines with macros."""
    found, quoted, begun, i = [], [], [], 0
    while i < len(text):
        c = text[i]
        if c == '"' or c == "'" and begun:                              # an apostrophe outside of brackets is part of a sentence
            end = i + 1
            while end < len(text) and text[end] not in (c, "\n"):
                end += 2 if text[end] == "\\" else 1
            if end < len(text) and text[end] == c:
                quoted.append((i, end))
                i = end
        elif c == "{":
            begun.append(i)
        elif c == "}" and begun:
            found.append((begun.pop(), i + 1))
        i += 1
    return found, quoted


def written(files: dict[str, bytes], path: str) -> set[str]:
    """What the functions of a pack put at a place of a storage: "text", "number", both, or nothing that can be seen."""
    name = r"(?<!\w)" + re.escape(re.sub(r"\[[^\]]*\]$", "", path).rpartition(".")[2].strip('"')) + r"\"?(?:\[[^\]]*\])?"
    value = name + r"(?:\s*:\s*\[?|\s+(?:set|append|prepend)\s+value\s+)"
    kinds = set()
    for file, body in files.items():
        if file.endswith(".mcfunction"):
            text = body.decode("utf-8", "replace")
            if re.search(value + "[\"']", text) or re.search(name + r"\s+(?:set|append|prepend)\s+string\s", text):
                kinds.add("text")
            if re.search(value + r"-?[\d.]", text) or re.search(r"store (?:result|success) (?:storage|entity|block) [^\n]*" + name + " (?:int|byte|short|long|float|double) ", text):
                kinds.add("number")
    return kinds


def read_out(text: str, files: dict[str, bytes], rules: Port) -> str:
    """{"nbt":"name","storage":"my:data"} in a text shows a value. Since 26.1 the game puts quotation marks around text and gives numbers a colour of
    their own. "interpret" reads a text without the marks, "plain" leaves a number without the colour."""
    if not rules.at("26.1"):
        return text
    places, quoted, out, last = None, [], [], 0
    for m in READS.finditer(text):
        if places is None:
            places, quoted = objects(text)
        around = [(a, b) for a, b in places if a < m.start() < b]
        if not around or m[3].startswith("{") or any(a < m.start() < b for a, b in quoted):
            continue
        a, b = max(around)
        own, inner = text[a + 1:b - 1], [(p, q) for p, q in places if a < p and q < b]
        for p, q in inner:
            own = own[:p - a - 1] + " " * (q - p) + own[q - a - 1:]
        if not re.search(r'(?<!\w)(?:storage|entity|block)"?\s*:', own) or re.search(r'(?<!\w)(?:interpret|plain)"?\s*:', own):
            continue
        kinds = written(files, m[3])
        word = "interpret" if kinds == {"text"} else "plain"
        if len(kinds) != 1:
            rules.ask("nbt_text", f"A text shows the value {m[3]!r}, and the pack does not say whether that is text or a number. Since 26.1 the game puts quotation marks around text that is read this way.",
                      'If it is text, write "interpret": true beside "nbt" (instead of "plain": true). A number is right as it is.')
        rules.note("a value shown in a text says whether it is text or a number")
        gap = " " if m[1] and '": ' in m[0] else ""
        out += [text[last:m.end()], f",{gap}{m[1]}{word}{m[1]}:{gap}true"]
        last = m.end()
    return "".join(out) + text[last:]


def data_files(files: dict[str, bytes], rules: Port) -> dict[str, bytes]:
    """Every file of a data pack in the new form."""
    out = {}
    for path, body in files.items():
        rules.file = path
        if path.startswith("data/") and path.endswith((".json", ".mcfunction")) and b"nbt" in body:
            body = read_out(body.decode("utf-8", "surrogateescape"), files, rules).encode("utf-8", "surrogateescape")
        if path.startswith("data/") and path.endswith(".json"):
            new = json_text(body, lambda value: rules.json_file(path, value), rules)
        elif path.startswith("data/") and path.endswith(".mcfunction"):
            text = body.decode("utf-8-sig", "surrogateescape")
            changed = rules.function(text)
            new = body if changed == text else changed.encode("utf-8", "surrogateescape")
        else:
            new = body
        if new is not None:
            out[moved(path, rules)] = new
    rules.file = ""
    return out


def moved(path: str, rules: Port) -> str:
    """Files that have to lie in another place."""
    if rules.at("26.3"):
        for old, new in (("worldgen/configured_feature", "worldgen/feature"), ("worldgen/configured_carver", "worldgen/carver")):
            path = re.sub(rf"^(data/[^/]+/(?:tags/)?){old}/", rf"\1{new}/", path)
    found = re.fullmatch(r"data/minecraft/tags/((?:worldgen/)?[^/]+)/(.+)\.json", path)
    if found:                                                           # the pack adds to a tag of the game
        new = rules.tag(found[2], found[1])
        path = f"data/minecraft/tags/{found[1]}/{new}.json"
    return path


def json_text(body: bytes, change, rules: Port) -> bytes | None:
    """A JSON file with a rule applied; None when the rule leaves it out. Untouched files stay byte for byte, changed ones keep their indenting."""
    try:
        old = json.loads(body.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError) as error:
        rules.ask("json", f"This file is not valid JSON ({error}), so nothing in it was translated.", "Correct that place; the game cannot read it either.")
        return body
    new = change(old)
    if new == old or new is None:
        return body if new == old else None
    indent = re.match(rb"\s*[\[{]\r?\n([ \t]+)", body)
    if indent:
        return (json.dumps(new, ensure_ascii=False, indent=indent[1].decode()) + ("\n" if body.endswith(b"\n") else "")).encode("utf-8")
    return json.dumps(new, ensure_ascii=False, separators=None if b'": ' in body else (",", ":")).encode("utf-8")


# ================================================================ files on the disk
def read(path: Path) -> dict[str, bytes]:
    """The files of a pack or a download, a folder or a zip. A single folder around everything is taken off when it holds the pack."""
    if path.is_dir():
        files = {f.relative_to(path).as_posix(): f.read_bytes() for f in sorted(path.rglob("*")) if f.is_file()}
    else:
        with zipfile.ZipFile(path) as z:
            files = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    if "pack.mcmeta" not in files:
        inner = [n for n in files if n.endswith("/pack.mcmeta")]
        top = inner[0].removesuffix("pack.mcmeta") if len(inner) == 1 else ""
        if top and all(n.startswith((top, "__MACOSX/")) for n in files):
            files = {n.removeprefix(top): b for n, b in files.items() if n.startswith(top)}
    return files


def write(files: dict[str, bytes], path: Path) -> None:
    """The same files give the same zip, whenever it is made."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files, key=lambda n: (n != "pack.mcmeta", n)):
            info = zipfile.ZipInfo(name, DATE)
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, files[name])


def kinds(files: dict[str, bytes]) -> list[str]:
    return [k for k, top in (("data", "data/"), ("resource", "assets/")) if any(n.startswith(top) for n in files)]


def every_pack(files: dict[str, bytes], change, inside: str = "") -> dict[str, bytes]:
    """Applies `change(name, files, kind)` to every pack in a download: the zip itself, folders in it, zips in it."""
    if "pack.mcmeta" in files:
        found = kinds(files)
        if len(found) > 1:
            raise PortError("This pack holds data/ and assets/ at once. Both count their versions differently, so one file cannot describe them.", "Make two packs of it, one with data/ and one with assets/, each with its own pack.mcmeta.")
        return change(inside or "the pack", files, found[0]) if found else files
    out, tops = dict(files), sorted({n.removesuffix("pack.mcmeta") for n in files if n.endswith("/pack.mcmeta")}, key=len)
    for top in tops:
        part = {n[len(top):]: b for n, b in files.items() if n.startswith(top)}
        if kinds(part):
            out = {n: b for n, b in out.items() if not n.startswith(top)} | {top + n: b for n, b in every_pack(part, change, inside + top.rstrip("/")).items()}
    for name, body in files.items():
        if name.endswith(".zip") and not any(name.startswith(t) for t in tops):
            try:
                with zipfile.ZipFile(io.BytesIO(body)) as z:
                    part = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
            except zipfile.BadZipFile:
                continue
            new = every_pack(part, change, inside + name)
            if new != part:
                box = io.BytesIO()
                with zipfile.ZipFile(box, "w", zipfile.ZIP_DEFLATED) as z:
                    for n in sorted(new, key=lambda n: (n != "pack.mcmeta", n)):
                        info = zipfile.ZipInfo(n, DATE)
                        info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
                        z.writestr(info, new[n])
                out[name] = box.getvalue()
    return out


def summary(rules: Port, limit: int = 6) -> list[str]:
    """What was done and what is left, as lines for a person."""
    lines = [f"  {n:5}  {text}" for text, n in rules.done.most_common(limit)]
    if len(rules.done) > limit:
        lines.append(f"         and {len(rules.done) - limit} other rules")
    for o in rules.open:
        lines += [f"  LOOK   {o['problem']}", f"         {o['file']}" if o["file"] else "", f"         -> {o['do']}"]
    return [line for line in lines if line]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("all", help="one zip for every version from 1.21.11 on")
    p.add_argument("pack", type=Path)
    p.add_argument("out", type=Path, nargs="?")
    p = sub.add_parser("to", help="the pack for one version")
    p.add_argument("version")
    p.add_argument("pack", type=Path)
    p.add_argument("out", type=Path, nargs="?")
    p = sub.add_parser("look", help="only say what would change")
    p.add_argument("pack", type=Path)
    p.add_argument("--mc", metavar="VERSION", help="for this version; default: the newest")
    for one in sub.choices.values():
        one.add_argument("--json", action="store_true", help="print the report as JSON")
    a = parser.parse_args(argv)
    try:
        if not a.pack.exists():
            raise PortError(f"There is no pack at {a.pack}.", "Correct the path.")
        named = a.version if a.command == "to" else getattr(a, "mc", None)
        target = None
        if named:
            found = mc_versions.read(named)
            if not found or not found["version"] or mc_versions.form(found["version"]) is None:
                raise PortError(f"{named!r} is no version this script can write.", f"Use one of: {', '.join(v for v in mc_versions.releases() if mc_versions.form(v))}.")
            target = found["version"]
        reports: dict[str, Port] = {}

        def change(name, files, kind):
            if json.loads(files["pack.mcmeta"].decode("utf-8-sig")).get("overlays", {}).get("entries") and a.command != "to":
                rules = Port(FIRST, FIRST)
                rules.ask("overlays", "This pack already holds folders for several versions, so it stays as it is.", "To change it, start from the pack as it was before that.")
                reports[name] = rules
                return files
            new, reports[name] = port(files, kind, target) if target else bundle(files, kind)
            return new
        files = read(a.pack)
        out = every_pack(files, change)
        if not reports:
            raise PortError(f"There is no pack in {a.pack}: no pack.mcmeta anywhere.", "Name the zip or the folder that holds pack.mcmeta beside data/ or assets/.")
        place = a.pack.resolve()
        goal = None if a.command == "look" else (a.out or place.with_name(f"{place.name if place.is_dir() else place.stem}-{target or 'all-versions'}.zip"))
        if goal:
            if goal.resolve() == place:
                raise PortError("The result would replace the pack itself.", "Give another name; keep the old pack.")
            write(out, goal)
        if a.json:
            print(json.dumps({"out": str(goal) if goal else None, "version": target or "all", "packs": {n: {"translated": dict(r.done), "open": r.open} for n, r in reports.items()}}, ensure_ascii=False, indent=1))
            return 0
        for name, rules in reports.items():
            print(f"{name}: {sum(rules.done.values())} places translated" + (f", {len(rules.open)} to look at" if rules.open else ""))
            print("\n".join(summary(rules)))
        if goal:
            print(f"\nWritten: {goal}\nNext: official_server.py check starts the official server with it; then trigger each thing once in the game.")
        return 0
    except PortError as error:
        print(f"Stopped: {error.problem}\nWhat to do: {error.do}", file=sys.stderr)
        return 2
    except zipfile.BadZipFile:
        print(f"Stopped: {a.pack} is not a zip that can be opened.\nWhat to do: Get the file again.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

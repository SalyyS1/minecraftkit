#!/usr/bin/env python3
"""Names for bones, cubes, clips, files, skills and functions that a person can work with.

    python3 names_kit.py check FILE_OR_FOLDER [--all|--json]   what reads like the output of a tool, with numbers and a better name
    python3 names_kit.py rename FILE --auto [--in FOLDER]       shows the list; add --yes to write it
    python3 names_kit.py rename FILE --map names.json           your own names: {"old": "new"} or {"bones": {...}, "animations": {...}}
    python3 names_kit.py rename FILE --map arm_r=right_arm,skill_reap=reap --yes
    python3 names_kit.py undo FILE_OR_FOLDER                    takes the last renaming back
    python3 names_kit.py words dragon                           plain names for typical things; without a word: the list
    python3 names_kit.py style PROJECT                          how this project writes sides and copies

check reads .bbmodel files, resource packs, data packs (folder or zip), MythicMobs and item configs, plugin source, the
places of a map and whole projects. Its findings are hints, never errors: a name is wrong only if nobody finds his way with it.
rename changes a model together with the configs, functions and code that call its clips and bones, or the files of a pack
together with everything that points to them. FOLDER is where those uses are looked for: the project, or the folder of the file.

Never touched: names that a plugin or a script reads, such as hitbox, h_head, p_seat, tag_name, prize, everything in minecraft:.
check also looks at the tree of a model: hitbox, clips that differ only in name, loose rows of effect pieces, empty groups.
The numbers behind the hints: references/naming.md. Only the standard library is needed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import time
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

TEXT = {".json", ".yml", ".yaml", ".mcfunction", ".mcmeta", ".java", ".kt", ".js", ".ts", ".py", ".sk", ".toml", ".properties", ".txt"}
SKIP = {"node_modules", "__pycache__", "history", "dist", "target", "libraries", "logs", "cache"}
MOST_FILES, MOST_BYTES, MOST_MODEL = 20_000, 3_000_000, 90_000_000


class Stop(Exception):
    """The wish cannot be carried out; the message says what to change."""


# ================================================================ words of people
# kind -> what to call the parts, the clips and the files. Counted in packs and configs that people made.
WORDS = {
    "humanoid": {"bones": "body head left_arm right_arm left_leg right_leg left_forearm right_forearm cape weapon hitbox", "animations": "idle walk run attack attack2 hurt death spawn wave sit"},
    "npc": {"bones": "body head left_arm right_arm left_leg right_leg hat apron tool", "animations": "idle talk wave; and what the person does: fishing, hammer, drum, sweep, knead, read"},
    "animal": {"bones": "body head left_ear right_ear jaw front_left_leg front_right_leg back_left_leg back_right_leg tail tail2", "animations": "idle walk run eat sit sleep attack hurt death"},
    "dragon": {"bones": "body neck neck2 head jaw left_wing left_wing2 right_wing right_wing2 tail tail2 tail3 front_left_leg back_left_leg", "animations": "idle walk fly glide bite tail_swipe fire_breath roar land takeoff death"},
    "bird": {"bones": "body head beak left_wing right_wing left_leg right_leg tail", "animations": "idle walk fly peck land"},
    "fish": {"bones": "body head jaw left_fin right_fin top_fin tail tail2", "animations": "idle swim bite jump death"},
    "spider": {"bones": "body head left_leg left_leg2 left_leg3 left_leg4 right_leg right_leg2 right_leg3 right_leg4", "animations": "idle walk bite web_shot jump death"},
    "slime": {"bones": "body core left_eye right_eye mouth", "animations": "idle jump land split slam death"},
    "golem": {"bones": "body head left_arm right_arm left_leg right_leg core", "animations": "idle walk smash throw stomp roar spawn death"},
    "boss": {"bones": "body head jaw left_arm right_arm left_leg right_leg weapon cape hitbox", "animations": "idle walk attack1 attack2 slam jump_combo roar spawn death; a long move in parts: beam_start, beam_loop, beam_end"},
    "furniture": {"bones": "base top door drawer drawer2 seat light", "animations": "open close use idle", "files": "table chair chair_2 bench lamp lantern shelf bookshelf cabinet rug clock big_table small_table"},
    "weapon": {"bones": "blade handle guard gem string", "animations": "idle draw shoot reload inspect attack attack2", "files": "sword axe bow crossbow shield staff spear trident scythe hammer mace dagger"},
    "armour": {"files": "helmet chestplate leggings boots armor hat mask crown wings backpack cape"},
    "crate": {"bones": "chest lid lock key light", "animations": "idle open close", "files": "chest chest_opening key crate_daily crate_vote"},
    "effect": {"bones": "ring slash beam smoke spark crack ball glow", "animations": "start loop end", "files": "slash slash2 explosion hit wave ring beam smoke fire ice lightning"},
    "vehicle": {"bones": "body front_left_wheel front_right_wheel back_left_wheel back_right_wheel door seat steering_wheel", "animations": "idle drive turn_left turn_right"},
    "datapack": {"functions": "load tick main init loop check update start stop reset give summon remove place uninstall", "holders": "#temp #count #time #target #id #max"},
    "mythic": {"skills": "Golem_Slam Golem_Slam_Damage Golem_Slam_Effect Golem_Spawn Golem_Death, or golem_slam golem_slam_damage", "files": "golem_mobs.yml golem_skills.yml"},
    "gui": {"files": "background icon button button_hover slot slot_empty bar bar_full arrow_left arrow_right close"},
    "sound": {"files": "hit hit2 impact1 impact2 death roar reload open close", "events": "boss.dragon.roar boss.dragon.hit"},
    "map": {"places": "spawn shop market pvp arena mine castle harbour vip info crate_daily npc_brokk village_house_01"},
    "plugin": {"classes": "QuestManager BossListener ArenaCommand ConfigLoader", "methods": "getName isActive hasPermission loadConfig sendMessage", "variables": "player target location item block result message config"},
}
ALIASES = {"character": "npc", "villager": "npc", "person": "humanoid", "player": "humanoid", "wolf": "animal", "cat": "animal", "horse": "animal", "pet": "animal", "beast": "animal", "wyvern": "dragon", "armor": "armour",
           "sword": "weapon", "bow": "weapon", "gun": "weapon", "chest": "crate", "vfx": "effect", "fx": "effect", "kill": "effect", "chair": "furniture", "car": "vehicle", "function": "datapack", "skill": "mythic", "region": "map",
           "warp": "map", "java": "plugin", "code": "plugin", "menu": "gui", "sounds": "sound"}

# A word only a specialist or our scripts use -> the word people use.
PLAIN = {"quillon": "guard", "ricasso": "blade", "tiller": "handle", "tasset": "leg_armor", "plinth": "base", "stile": "frame", "mantel": "shelf", "lintel": "beam", "gable": "roof", "hearth": "fireplace",
         "pauldron": "shoulder", "rerebrace": "arm_armor", "greave": "leg_armor", "sabaton": "boot", "haft": "handle", "armour": "armor", "husk": "body", "mover": "root", "pelvis": "hip"}
BONE_WORDS = {"fore": "forearm", "lid": "eyelid", "brow": "eyebrow"}               # only beside a side: a chest has a lid too
SIDES = {"r": "right", "l": "left"}
CORNERS = {"fl": ("front", "left"), "fr": ("front", "right"), "bl": ("back", "left"), "br": ("back", "right"), "lf": ("front", "left"), "rf": ("front", "right"), "lb": ("back", "left"), "rb": ("back", "right")}

# Names that somebody else reads. ModelEngine: hitbox and the short prefixes. This kit: crates, weapons, kill effects, films.
KEEP = re.compile(r"(?i)(hitbox|shadow|mount|driver|seat|head|jaw|root|camera|camera_target|victim|prize|shine|other_\d+|chip\d*|cape|elytra|"
                  r"(h|hi|b|ob|ul|p|g|il|ir|ih|tag|seat|seg|mount)_.+|p(head|body|left_arm|right_arm|left_leg|right_leg)(_.*)?)")
OPEN = ("fp_", "gui_", "tint_", "web_")                                            # here only the beginning is read, the rest is free
FIND = ("eye", "left_eye", "right_eye", "jaw", "mouth", "blade", "gem", "door", "handle", "lamp", "light", "screen", "lock", "button", "seat", "string")
DEFAULT_CUBE = re.compile(r"(?i)(cube|element|box)?[ _]*\d*")
HASH = re.compile(r"(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{8,64}")
MEASURE = re.compile(r"(?i)(?:^|_)(?:cone|circle|lane|ring|line|box|square|beam|mark|size|r|w)(?:_\d+(?:x\d+)?){1,}(?:_\d+)*$|\d+x\d+_\d+|(?:_\d+){3,}")


def words(kind: str = "") -> dict[str, list[str]]:
    """Plain names for a typical thing: words("dragon")["bones"]. Unknown kinds give the nearest one or an empty dict."""
    key = kind.lower().strip().replace(" ", "_")
    key = ALIASES.get(key, key)
    if key not in WORDS:
        key = next((k for k in WORDS if k in key or key and key in k), "")
    return {k: v.split() if ";" not in v and "," not in v else [v] for k, v in WORDS.get(key, {}).items()}


# ================================================================ one author, one habit
@dataclass(frozen=True)
class Hand:
    """How one author writes. One work keeps one hand; two works may differ."""
    side: str = "front"             # front: left_arm, back: arm_left, joined: leftarm
    count: str = "bare"             # bare: tail, tail2; one: tail1, tail2; under: tail, tail_2
    corner: str = "front_left"      # front_left_leg or left_front_leg
    first: str = "left"             # which side stands first in the list of groups

    def name(self, base: str, side: tuple[str, ...] = (), number: int = 1, many: bool = False) -> str:
        """name("leg", ("front", "left"), 2, True) -> front_left_leg2"""
        if len(side) == 2 and self.corner == "left_front":
            side = side[::-1]
        if not side:
            out = base
        elif self.side == "back" and side[0] in ("left", "right") and len(side) == 1:
            out = f"{base}_{side[0]}"
        elif self.side == "joined" and side[0] in ("left", "right") and len(side) == 1 and "_" not in base:
            out = side[0] + base
        else:
            out = "_".join((*side, base))
        if not many or number == 1 and self.count != "one":
            return out
        return f"{out}{'_' if self.count == 'under' or out[-1:].isdigit() else ''}{number}"


USUAL = Hand()


def pick(seed: str | None = None) -> Hand:
    """The hand of a work. The same seed always writes the same way; without one: the most common habits.
    The shares follow the count: left_arm is by far the most common, arm_left and leftarm are the others people use."""
    if not seed:
        return USUAL
    roll = hashlib.sha256(f"hand of {seed}".encode()).digest()
    take = lambda byte, options: next(name for name, until in options if byte < until)
    return Hand(take(roll[0], (("front", 160), ("back", 210), ("joined", 256))), take(roll[1], (("bare", 175), ("one", 225), ("under", 256))),
                take(roll[2], (("front_left", 140), ("left_front", 256))), take(roll[3], (("left", 128), ("right", 256))))


def seed_of(path) -> str | None:
    """The project a file belongs to: the namespace in the nearest mckit.json above it."""
    for folder in Path(path).absolute().parents:
        file = folder / "mckit.json"
        if file.is_file():
            try:
                return str(json.loads(file.read_text(encoding="utf-8-sig")).get("namespace") or folder.name)
            except (ValueError, OSError, AttributeError):
                return folder.name
    return None


def hand_of(names, hand: Hand = USUAL) -> Hand:
    """The habit that the names already show, so that new names fit to the old ones."""
    front = sum(bool(re.match(r"(?i)(left|right)_", n)) for n in names)
    back = sum(bool(re.search(r"(?i)_(left|right)\d*$", n)) for n in names)
    joined = sum(bool(re.match(r"(left|right)[a-z]", n)) for n in names)
    most = max((front, "front"), (back, "back"), (joined, "joined"))
    return Hand(most[1] if most[0] > 1 else hand.side, hand.count, hand.corner, hand.first)


# ================================================================ bones and cubes
@dataclass
class Parsed:
    old: str
    prefix: str = ""
    side: tuple[str, ...] = ()
    base: str = ""
    number: int | None = None
    tells: tuple[str, ...] = ()


def parse(name: str, others: set[str] = frozenset(), everything: bool = False) -> Parsed | None:
    """Takes a name apart if it shows a sign of a generator. None: the name is fine or belongs to somebody else."""
    prefix = next((p for p in OPEN if name.startswith(p) and len(name) > len(p)), "")
    if not prefix and KEEP.fullmatch(name) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        return None
    tokens, tells, side, number = [t for t in name[len(prefix):].split("_") if t], [], (), None
    if not tokens:
        return None
    if tokens[0] == "fx" and len(tokens) > 1:
        tokens, tells = tokens[1:], ["prefix"]
        if (thing := re.sub(r"_?\d+$", "", name[3:])) in others:                       # the ring and the light around it
            tokens.insert(len(tokens) - bool(re.fullmatch(r"\d+|[rl]\d*", tokens[-1])), "effect")
    if tokens[0] == "v" and len(tokens) > 1 and "victim" in others:
        tokens[0] = "victim"
        tells.append("prefix")
    if len(tokens) > 2 and re.fullmatch(r"[a-km-qs-z]", tokens[0]) and not prefix:        # t_leg_l: whose leg stays in front
        prefix, tokens = tokens[0] + "_", tokens[1:]
    grid = [t for t in tokens if re.fullmatch(r"\d{3}", t) and any(re.fullmatch(re.escape(name.split(t)[0]) + r"0\d\d(_.*)?", o) for o in others)]
    if grid and len(tokens) > len(grid):
        tokens = [t for t in tokens if t not in grid and t != "core"] or tokens[:1]
        tells.append("grid")
    edge = [t for t in tokens if re.fullmatch(r"edge\d+", t)]
    if edge and len(tokens) > 1:
        tokens = [t for t in tokens if t not in edge]
        tells.append("splinter")
    if len(tokens) > 1 and re.fullmatch(r"(?:22|45|67|90|135|180)", tokens[-1]) and f"{'_'.join(tokens[:-1])}_{int(tokens[-1]) - 1}" not in others:
        tokens = tokens[:-1]
        tells.append("angle")
    last = tokens[-1]
    if len(tokens) > 1 and last.isdigit():
        number, tokens = int(last), tokens[:-1]
        stem = name[: -len(last)]
        if everything or stem + "0" in others or stem + "00" in others:
            tells.append("row")
    elif len(tokens) > 1 and re.fullmatch(r"[rl]\d+", last):
        number, side, tokens = int(last[1:]), (SIDES[last[0]],), tokens[:-1]
        tells.append("side")
    elif m := re.fullmatch(r"([a-z]{2,})(\d+)", last):
        if prefix and name[: -len(m[2])] not in others or m[1] + "0" in {o.split("_")[-1] for o in others} and name[: -len(m[2])] + "0" in others:
            number, tokens[-1] = int(m[2]), m[1]
            tells.append("row")
    elif len(tokens) > 1 and last in "bf" and {name[:-1] + "b", name[:-1] + "f"} <= set(others) and name[:-1] + "a" not in others:
        side, tokens = ({"b": "back", "f": "front"}[last],), tokens[:-1]
        tells.append("side")
    elif len(tokens) > 1 and re.fullmatch(r"[a-hm-q]", last) and sum(o != name and re.fullmatch(re.escape(name[:-1]) + "[a-hm-q]", o) is not None for o in others):
        number, tokens = ord(last) - 96, tokens[:-1]
        tells.append("letter")
    for at in () if side else dict.fromkeys((len(tokens) - 1, 0, *range(len(tokens)))):
        if len(tokens) > 1 and tokens[at] in {**SIDES, **CORNERS}:
            if at == 0 and tokens[0] in SIDES and not {"l_" + name[2:], "r_" + name[2:]} <= set(others):
                continue                                             # l_ alone is a leash in ModelEngine
            short = tokens.pop(at)
            side = CORNERS.get(short) or (SIDES[short],)
            tells.append("side")
            break
    if side and tokens:
        tokens = [BONE_WORDS.get(t, t) for t in tokens]
    better = [PLAIN.get(t, t) for t in tokens]
    if better != tokens and not (tokens == ["mover"] and "root" in others):
        tells.append("word")
        tokens = better
    elif tokens == ["mover"]:
        tokens = ["body" if "body" not in others else "main"]
        tells.append("word")
    if len(tokens) > 1 and tokens[0] in ("left", "right") and not side and tells:      # victim parts are written out already
        side, tokens = (tokens[0],), tokens[1:]
    return Parsed(name, prefix, side, "_".join(tokens), number, tuple(tells)) if tells else None


def plain_names(names: list[str], hand: Hand = USUAL, everything: bool = False) -> list[str]:
    """New names for a list of groups, in the same order. Names without a sign of a generator stay as they are.
    everything: also turn tail_1, tail_2 into tail, tail2; for names that a script made up and nobody has seen yet."""
    others, out, families = set(names), list(names), {}
    parsed = [parse(n, others, everything) for n in names]
    taken = {n for n, p in zip(names, parsed) if p is None}
    for i, p in enumerate(parsed):
        if p:
            families.setdefault((p.prefix, p.side, p.base), []).append(i)
    for (prefix, side, base), members in families.items():
        members.sort(key=lambda i: (parsed[i].number is not None, parsed[i].number or 0, i))
        bare = prefix + hand.name(base, side)
        many, number = len(members) > 1 or bare in taken, 1
        for i in members:
            while (new := prefix + hand.name(base, side, number, many)) in taken:
                number, many = number + 1, True
            out[i] = new
            taken.add(new)
    moved = {names[i]: out[i] for i, p in enumerate(parsed) if p and p.number is not None}
    for i, p in enumerate(parsed):                                   # lamp_4 became lamp5, so lamp_4_glass goes with it
        owner = max((o for o in moved if names[i].startswith(o + "_")), key=len, default=None) if p is None and not KEEP.fullmatch(names[i]) else None
        if owner and (new := moved[owner] + names[i][len(owner):]) not in taken:
            out[i] = new
            taken.add(new)
    return out


def plain_cubes(names: list[str], groups=(), named=(), all_of_them: bool = True) -> list[str]:
    """Cubes keep the default name "cube", except those that somebody looks for: `named`, a hitbox, and a few single parts such
    as an eye or a blade whose group has another name."""
    count, others = Counter(names), set(names)
    free = max(1, round(len(names) * .05))
    out = []
    for name in names:
        keep = name in named or KEEP.fullmatch(name) and name.lower() in ("hitbox", "mount", "seat", "shadow") or DEFAULT_CUBE.fullmatch(name)
        if not keep and name in FIND and count[name] == 1 and name not in groups and free:
            keep, free = True, free - 1
        out.append(name if keep or not all_of_them and not cube_tell(name, others) else "cube")
    return out


def made_up(names: list[str]) -> bool:
    """Do most cubes have a name of their own, as only a script gives them?"""
    named, others = [n for n in names if not DEFAULT_CUBE.fullmatch(n)], set(names)
    return len(names) >= 12 and len(named) > .5 * len(names) and (len(set(named)) > .2 * len(names) or sum(cube_tell(n, others) for n in named) > .2 * len(names))


def cube_tell(name: str, others=frozenset()) -> bool:
    """A numbered splinter, a side as one letter, a grid or an angle in the name of a cube."""
    return bool(parse(name, set(others)) or re.search(r"_(edge)?\d+$|_(north|south|east|west)$", name))


# ================================================================ reading and writing a .bbmodel
def groups_of(model: dict) -> list[dict]:
    """All groups in the order of the list. Blockbench 5 keeps their data apart from the tree: both places are returned as one."""
    data = {g.get("uuid"): g for g in model.get("groups") or [] if isinstance(g, dict)}
    out = []

    def walk(nodes, parent):
        for node in nodes or []:
            if isinstance(node, dict):
                more = data.get(node.get("uuid"), {})
                out.append({"uuid": node.get("uuid"), "name": str(node.get("name") or more.get("name") or ""), "parts": [p for p in (node, more) if "name" in p], "parent": parent})
                walk(node.get("children"), out[-1]["name"])

    walk(model.get("outliner"), None)
    return out


def cubes_of(model: dict) -> list[dict]:
    return [e for e in model.get("elements") or [] if isinstance(e, dict) and e.get("type", "cube") in ("cube", "mesh")]


def clips_of(model: dict) -> list[dict]:
    return [a for a in model.get("animations") or [] if isinstance(a, dict)]


def set_bones(model: dict, names: list[str]) -> list[tuple[str, str]]:
    """New names for the groups, in the order of groups_of, in the tree, in the group list and in every animation."""
    done, by_id = [], {}
    for group, new in zip(groups_of(model), names):
        by_id[group["uuid"]] = new
        if new != group["name"]:
            done.append((group["name"], new))
            for part in group["parts"]:
                part["name"] = new
    for clip in clips_of(model):
        for key, animator in (clip.get("animators") or {}).items():
            if isinstance(animator, dict) and key in by_id and "name" in animator:
                animator["name"] = by_id[key]
    return done


def order_sides(model: dict, hand: Hand) -> None:
    """Puts left before right, or the other way round, among groups that hang on the same parent. Groups at the top stay where
    they are, because some tools take the first of them."""
    data = {g.get("uuid"): g for g in model.get("groups") or [] if isinstance(g, dict)}
    name = lambda n: str(n.get("name") or data.get(n.get("uuid"), {}).get("name") or "") if isinstance(n, dict) else ""

    def walk(node):
        children = node.get("children") or []
        where = {name(c): i for i, c in enumerate(children) if name(c)}
        for left, i in list(where.items()):
            right = re.sub(r"left", "right", left)
            if right != left and right in where and (i < where[right]) != (hand.first == "left"):
                children[i], children[where[right]] = children[where[right]], children[i]
                where[left], where[right] = where[right], i
        for child in children:
            if isinstance(child, dict):
                walk(child)

    for top in model.get("outliner") or []:
        if isinstance(top, dict):
            walk(top)


def plain_model(model: dict, hand: Hand = USUAL, named=(), everything: bool = True) -> list[tuple[str, str]]:
    """Gives a model that a script built the names of a person, in place. Clips keep their names: other files call them.
    Returns the groups that got a new name."""
    groups = [g["name"] for g in groups_of(model)]
    new = plain_names(groups, hand, everything)
    done = set_bones(model, new)
    cubes = cubes_of(model)
    for cube, name in zip(cubes, plain_cubes([str(c.get("name", "")) for c in cubes], new, named)):
        cube["name"] = name
    order_sides(model, hand)
    return done


def dress(model, words=(), named=(), hand: Hand = USUAL) -> list[tuple[str, str]]:
    """The last step of a script that builds a model, right before `save(path)` or `save(path, names="keep")`: the groups get
    the names that stand in the file. `words`: name in the script -> name in the file, the maker's own choice; every other group
    is written out in his `hand`. `named`: cubes that keep their name. A wrong word stops the script, so that both agree."""
    words, look = dict(words), {"outliner": model.roots, "elements": model.cubes, "animations": model.anims}
    groups = [g["name"] for g in groups_of(look)]
    if lost := [w for w in words if w not in groups] + [c for c in named if c not in {cube["name"] for cube in model.cubes}]:
        raise Stop("no group or cube with this name in the script: " + ", ".join(lost))
    auto = plain_names([words.get(g, g) for g in groups], hand, True)
    names = [words.get(g, new) for g, new in zip(groups, auto)]
    if double := [n for n, count in Counter(names).items() if count > 1]:
        raise Stop("two groups would have the name " + ", ".join(double))
    done = set_bones(look, names)
    for cube, name in zip(model.cubes, plain_cubes([c["name"] for c in model.cubes], names, named)):
        cube["name"] = name
    order_sides(look, hand)
    return done


def old_names(path, renamed) -> bool:
    """True if a file from an earlier run stands there and still has the names of the script. It keeps them: configs may use them."""
    try:
        before = {g["name"] for g in groups_of(json.loads(Path(path).read_text(encoding="utf-8")))}
    except (OSError, ValueError, AttributeError, TypeError):
        return False
    return bool(before & ({old for old, _ in renamed} - {new for _, new in renamed}))


# ================================================================ packs written by our own scripts
def _film(ns):
    """Functions that play a clip: clip_pack, and crates and films that use it."""
    return [(r"film/(.+)/p(\d+)", r"film/\1/frames/\2_parts"), (r"film/(.+)/t(\d+)", r"film/\1/frames/\2"), (r"film/(.+)/v(\d+)", r"film/\1/frames/\2_body"),
            (r"film/(.+)/r(\d+)", lambda m: f"film/{m[1]}/frames/part{int(m[2]) + 1}"), (r"film/(.+)/run", r"film/\1/tick"),
            ("adopt", "setup"), ("live", "loop"), ("run", "update"), ("sweep", "cleanup"), ("sweep/root", "cleanup/effect"), ("sweep/body", "cleanup/body"), ("vanish", "remove_body"), ("kill/begin", "kill/play")]


NOTE = "# Everything in film/ is made from the model: change the model and export again, not these files."
TABLES = {
    "clip": {"functions": _film, "objectives": {"t": "time", "at": "started", "gone": "hidden"}, "holders": {}, "note": NOTE},
    "crate": {"functions": lambda ns: [*_film(ns), ("claim", "new_show"), ("dress", "set_items"), ("heir", "take_over"), ("late", "pay_late"), ("land", "landed"), ("poke", "left_click"), ("poked", "left_clicked"), ("touch", "right_click"),
                                       ("touched", "right_clicked"), ("using", "use_key"), ("owner", "check_player"), ("seen", "find_show"), ("stands", "check_stations"), ("stand", "check_station"), ("unplace", "remove_station"),
                                       ("show", "show_item"), (r"others/(.+)", r"other_items/\1"), (r"swap/(\d+)", r"play_short/\1")],
              "objectives": {"t": "time", "at": "started"}, "holders": {"n": "count"}, "note": NOTE},
    "hands": {"functions": lambda ns: [("away", "put_away"), ("stow", "reset_items"), ("down", "killed"), ("unmark", "hide_mark"),
                                       *((rf"(?!give/)([^/]+)/{old}", rf"\1/{new}") for old, new in (("run", "tick"), ("out", "launch"), ("loaded", "after_reload"), ("press", "right_click"), ("click", "left_click"), ("try", "try_shoot"), ("write", "save_ammo"), ("count", "read_ammo"), ("show", "show_ammo"),
                                          ("spent", "check_ammo"), ("fired", "after_shot"), ("stray", "spread"), ("aside", "spread_shot"), ("struck", "hit"), ("wall", "hit_wall"), ("rested", "charged"), ("ground", "smash_hit"), ("quake", "smash_damage"), ("rest", "stop"),
                                          (r"go/(\w+)", r"start/\2"), (r"step/(\w+)", r"play/\2"), (r"at/(\w+)", r"events/\2")))],
              "objectives": {"u": "last_use", "h": "holding", "w": "weapon", "s": "scene", "t": "time", "f": "frame", "a": "ammo", "c": "combo", "l": "last_click", "r": "ready_at", "p": "pressed_at", "m": "mark_until"}, "holders": {},
              "models": [(r"item/([^/]+)/f(\d+)", r"item/\1/frames/\2"), (r"item/([^/]+)/o(\d+)", r"item/\1/frames/\2_others"), (r"item/([^/]+)/u(\d+)", r"item/\1/frames/\2_use")],
              "text": [("# u last tick of the right button, h held, w weapon, s scene, t tick of the scene, f frame, a ammunition, c blow in a row, l last blow, r ready again, p button went down, m mark shown until", "# The times count in game ticks.")]},
    "cutscene": {"functions": lambda ns: [("adopt", "setup"), ("live", "loop"), ("gone", "remove"), ("over", "finish"), ("cam", "camera"), ("light", "lights_on"), ("sweep", "cleanup"), ("sweep/one", "cleanup/entity"), ("home", "restore"),
                                          ("home/go", "restore/teleport"), (r"home/(.+)", r"restore/\1"), (r"(?!(?:play|near|all|check|forget)/)([^/]+)/dim", r"\1/fade_out"), (r"(?!(?:play|near|all|check|forget)/)([^/]+)/run", r"\1/tick")],
                 "objectives": {"s": "session", "f": "scene", "t": "time", "p": "phase", "w": "delay", "n": "last_seen", "k": "look_again", "q": "queue"},
                 "holders": {"s": "session", "f": "scene", "t": "time", "p": "phase", "w": "delay", "c": "count"}},
}


def table_for(kind: str, ns: str, names, models=()) -> dict:
    """{old: new} for functions, models, objectives and score holders of a pack that one of our scripts wrote."""
    table = TABLES[kind]

    def match(rules, have):
        out, taken = {}, set(have)
        for name in sorted(have):
            for rule, better in rules:
                m = re.fullmatch(rule, name)
                if m:
                    new = better(m) if callable(better) else m.expand(better)
                    if new not in taken:
                        out[name] = new
                        taken.add(new)
                    break
        return out

    return {"functions": match(table["functions"](ns), names), "models": match(table.get("models", ()), models),
            "objectives": {f"{ns}.{a}": f"{ns}.{b}" for a, b in table["objectives"].items()}, "holders": {f"#{a}": f"#{b}" for a, b in table["holders"].items()}}


FUNCTION = r"(\bfunction\s+|\"function\"\s*:\s*\"|schedule clear\s+)"


def _swap(text: str, ns: str, table: dict, tag: bool = False) -> str:
    """Writes the new names into one file of a pack."""
    if table["functions"]:
        new = lambda m: f"{m[1]}{ns}:{table['functions'].get(m[2], m[2])}"
        text = re.sub(rf"{FUNCTION}{re.escape(ns)}:([a-z0-9_./-]+)(?![a-z0-9_./$-])", new, text, flags=re.M)
        if tag:
            text = re.sub(rf"(\")#?{re.escape(ns)}:([a-z0-9_./-]+)(?=\")", new, text)
    if table["models"]:
        text = re.sub(rf"(\"){re.escape(ns)}:([a-z0-9_./-]+)(?=\")", lambda m: f"{m[1]}{ns}:{table['models'].get(m[2], m[2])}", text)
    if table["objectives"]:
        text = re.sub(rf"(?<![\w.:/#-]){re.escape(ns)}\.[a-z_]+(?![\w.:/-])", lambda m: table["objectives"].get(m[0], m[0]), text)
    if table["holders"]:
        text = re.sub(r"(?<![\w:/.])#[a-z]+(?![\w:/.-])", lambda m: table["holders"].get(m[0], m[0]), text)
    return text


def plain_pack(kind: str, ns: str, data: dict, resources: dict | None = None, spaces: dict | None = None) -> tuple[dict, dict]:
    """The files of a data pack and a resource pack, as our scripts build them, with names a person can read. Only inner names
    change: everything a player or a guide calls (play/, give/, stop, uninstall) and every saved value keeps its name.
    spaces: {namespace: kind} of further packs inside, for films with models."""
    both = [dict(data), dict(resources or {})]
    for space, sort in {ns: kind, **(spaces or {})}.items():
        table = table_for(sort, space, [k.split("/function/", 1)[1][:-11] for k in both[0] if k.startswith(f"data/{space}/function/")],
                          [k.split("/models/", 1)[1][:-5] for k in both[1] if k.startswith(f"assets/{space}/models/")])
        used = {a for a in table["objectives"] if any(re.search(rf"objectives add {re.escape(a)}(?![\w.])", v) for k, v in both[0].items() if isinstance(v, str))}
        whole = "\n".join(v if isinstance(v, str) else json.dumps(v) for files in both for v in files.values() if not isinstance(v, bytes))
        free = lambda word: not re.search(rf"(?<![\w.:/#-]){re.escape(word)}(?![\w.:/-])", whole)          # a word that is taken stays with its owner
        table["objectives"] = {a: b for a, b in table["objectives"].items() if a in used and free(b)}
        table["holders"] = {a: b for a, b in table["holders"].items() if free(b)}
        for n, files in enumerate(both):
            out = {}
            for path, body in files.items():
                for sort_, folder, end in (("functions", f"data/{space}/function/", ".mcfunction"), ("models", f"assets/{space}/models/", ".json")):
                    if path.startswith(folder) and path.endswith(end):
                        name = path[len(folder):-len(end)]
                        path = f"{folder}{table[sort_].get(name, name)}{end}"
                tag = "/tags/function/" in path
                if isinstance(body, str):
                    body = _swap(body, space, table, tag)
                elif not isinstance(body, bytes):
                    body = json.loads(_swap(json.dumps(body, ensure_ascii=False), space, table, tag))
                out[path] = body
            both[n] = out
        load = f"data/{space}/function/load.mcfunction"
        if isinstance(both[0].get(load), str):
            for old, new in TABLES[sort].get("text", ()):
                both[0][load] = both[0][load].replace(old, new)
            if TABLES[sort].get("note"):
                both[0][load] = f"{TABLES[sort]['note']}\n{both[0][load]}"
    return both[0], both[1]


def plain_pictures(assets: dict, pages: dict[str, str]) -> dict[str, str]:
    """{hash: name} for pictures and models that a script named by their content: the page that shows them and a number.
    pages: {name of the page: its text}. A picture shows itself by its hash or by its letter in a font."""
    order, letters = {}, {}
    for path, body in assets.items():
        name = path.rsplit("/", 1)[-1].split(".")[0].removeprefix("head_")
        if HASH.fullmatch(name) and len(name) == 10 and ("/textures/" in path or "/models/" in path):
            order.setdefault(name, len(order))
        if "/font/" in path and path.endswith(".json"):
            for provider in json.loads(body if isinstance(body, str) else json.dumps(body) if isinstance(body, dict) else body.decode()).get("providers", []):
                key = str(provider.get("file", "")).rsplit("/", 1)[-1].split(".")[0]
                for letter in "".join(provider.get("chars", [])):
                    letters.setdefault(key, set()).add(letter)
    seen = {k: [(page, min(at)) for page, text in pages.items() if (at := [text.find(x) for x in (k, *letters.get(k, ())) if x in text])] for k in order}
    out, count = {}, Counter()
    for k in sorted(order, key=lambda k: (seen[k][0][0] if len({p for p, _ in seen[k]}) == 1 else "~", seen[k][0][1] if seen[k] else 0, order[k])):
        used = {re.sub(r"[^a-z0-9_]+", "_", page.lower()) for page, _ in seen[k]}
        base = "picture" if not used else used.pop() if len(used) == 1 else "shared"
        count[base] += 1
        out[k] = base + (f"_{count[base]}" if count[base] > 1 else "")
    return out


def in_use(target, before: dict, after: dict) -> bool:
    """Does a pack from an earlier run, a zip or a folder, still have the old names? Then a server may already know them."""
    target, gone = Path(target), set(before) - set(after)
    try:
        if target.is_dir():
            return any((target / name).is_file() for name in gone)
        if target.is_file():
            with zipfile.ZipFile(target) as z:
                return bool(gone & set(z.namelist()))
    except (OSError, zipfile.BadZipFile):
        pass
    return False


def export(kind: str, ns: str, data: dict, resources: dict, target, wish: str = "auto", spaces: dict | None = None) -> tuple[dict, dict]:
    """What a script writes: plain names in a new pack, the old names where a pack from before has them. target: the data pack.
    wish: auto, plain (rename an old pack too) or keep."""
    if wish == "keep":
        return data, resources
    new = plain_pack(kind, ns, data, resources, spaces)
    if wish == "auto" and in_use(target, data, new[0]):
        print(f"{Path(target).name} is there already with its old inner names, so they stay. --names plain gives it the new ones; then replace both packs on the server")
        return data, resources
    return new


MARK_SHAPE = {"cone": lambda n: f"{n[0]} blocks, {n[1]} degrees" if len(n) > 1 else f"{n[0]} blocks", "circle": lambda n: f"{n[0]} blocks", "ring": lambda n: f"{n[0]} blocks", "lane": lambda n: f"{n[0].replace('x', ' by ')} blocks"}


def plain_mythic(files: dict, owner: str, mark: str = "MCKitMark") -> dict:
    """The files of mythic_kit with names by use: Reap_Damage instead of Reap_Hit1, Golem_Warning_Cone instead of a name made of
    sizes. owner: the pack or the boss, because skills, mobs and models share one list on the whole server."""
    out, marks, models, seen = {}, {}, {}, Counter()
    text = {k: v for k, v in files.items() if isinstance(v, str)}
    whole = "\n".join(v for k, v in sorted(text.items()) if k.endswith(".yml"))
    for name in dict.fromkeys(re.findall(rf"\b{re.escape(mark)}_[A-Za-z0-9_]+", whole)):
        shape = next((s for s in MARK_SHAPE if name[len(mark) + 1:].startswith(s + "_")), None)
        if shape:
            seen[shape] += 1
            sizes = name[len(mark) + len(shape) + 2:].split("_")
            stay = sizes.pop()
            if shape in ("circle", "lane"):                                                      # 6_5 was 6.5
                sizes = [".".join(sizes)]
            elif len(sizes) > 2:
                sizes[:2] = [f"{sizes[0]}.{sizes[1]}"]
            marks[name] = (f"{owner}_Warning_{shape.capitalize()}{seen[shape] if seen[shape] > 1 else ''}", f"{MARK_SHAPE[shape](sizes)}, gone after {int(stay) / 20:g} s")
    low, seen = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", owner).lower(), Counter()
    for name in dict.fromkeys(re.findall(r"\bmckit_mark_[a-z]+(?:_\d+)?\b", whole)):
        shape = name.split("_")[2]
        seen[shape] += 1
        models[name] = f"{low}_warning_{shape}{seen[shape] if seen[shape] > 1 else ''}"
    swap = {**{k: v[0] for k, v in marks.items()}, **models, mark: f"{owner}_Warning"}

    def better(body: str) -> str:
        body = re.sub(rf"\b(?:{'|'.join(map(re.escape, sorted(swap, key=len, reverse=True)))})\b", lambda m: swap[m[0]], body) if swap else body
        body = re.sub(r"(?<=[A-Za-z0-9])_Hit(\d+)\b", lambda m: "_Damage" + (m[1] if m[1] != "1" else ""), body)
        return re.sub(r"(?<=[A-Za-z0-9])_Zone(\d+)\b", lambda m: "_Area" + (m[1] if m[1] != "1" else ""), body)

    for path, body in files.items():
        if isinstance(body, str) and path.endswith(".yml"):
            body = better(body)
            for new, what in marks.values():
                body = re.sub(rf"(?m)^{re.escape(new)}:$", f"# {what}\n{new}:", body, count=1)
        elif isinstance(body, str) and "/marks/" in path:
            for old in sorted(models, key=len, reverse=True):
                body = body.replace(old, models[old])
        path = re.sub(r"mckit_mark_\w+(?=\.bbmodel)", lambda m: models.get(m[0], m[0]), path)
        out[path.replace("/marks.yml", "/warnings.yml").replace("/marks/", "/warnings/")] = body
    return out


def export_mythic(files: dict, owner: str, out, mark: str = "MCKitMark", wish: str = "auto") -> dict:
    """What mythic_kit writes: plain names, or the old ones where the folder has a pack from before, which other configs may call."""
    if wish == "keep":
        return files
    old = re.compile(rf"_(?:Hit|Zone)\d+\b|\b{re.escape(mark)}_")
    before = [Path(out) / name for name, body in files.items() if name.endswith(".yml") and isinstance(body, str) and old.search(body)]
    if wish == "auto" and any(f.is_file() and old.search(f.read_text(encoding="utf-8", errors="replace")) for f in before):
        print(f"{out} has this pack already with its old names, so they stay. --names plain gives it the new ones; then delete the old pack on the server first")
        return files
    return plain_mythic(files, owner, mark)


# ================================================================ reading a folder, a zip or a file
def project_root(path: Path) -> Path | None:
    for folder in (path, *path.absolute().parents):
        if (folder / "mckit.json").is_file():
            return folder
    return None


def listed(root: Path) -> list[Path]:
    """Files of a folder without hidden ones, build output and other people's libraries."""
    out, stack = [], [root]
    while stack:
        for f in sorted(stack.pop().iterdir()):
            if f.name.startswith(".") or f.is_symlink():
                continue
            if f.is_dir():
                if f.name.lower() not in SKIP and not (f / ".made-by-mckit").exists():
                    stack.append(f)
            elif len(out) < MOST_FILES:
                out.append(f)
    return out


def read(target: Path) -> dict[str, bytes | None]:
    """Relative name -> content of the files whose text matters; pictures and sounds only count by their name."""
    wanted = lambda name, size: (Path(name).suffix.lower() in TEXT and size <= MOST_BYTES) or (name.endswith(".bbmodel") and size <= MOST_MODEL)
    if target.is_dir():
        return {f.relative_to(target).as_posix(): f.read_bytes() if wanted(f.name, f.stat().st_size) else None for f in listed(target)}
    if zipfile.is_zipfile(target):
        with zipfile.ZipFile(target) as z:
            return {i.filename: z.read(i) if wanted(i.filename, i.file_size) else None for i in z.infolist()[:MOST_FILES] if not i.is_dir()}
    if not target.is_file():
        raise Stop(f"There is nothing at {target}.")
    return {target.name: target.read_bytes()}


def text_of(body: bytes | None) -> str:
    return (body or b"").decode("utf-8-sig", errors="replace")


def json_of(body: bytes | None):
    try:
        return json.loads(text_of(body))
    except ValueError:
        return None


# ================================================================ check
@dataclass
class Finding:
    where: str
    kind: str
    sign: str
    says: str
    better: str = ""

    def as_dict(self):
        return self.__dict__

    def __str__(self):
        return f"{self.where}: {self.says}" + (f"\n    Better: {self.better}" if self.better else "")


def some(items, most=4) -> str:
    items = list(dict.fromkeys(items))
    return ", ".join(items[:most]) + (f" and {len(items) - most} more" if len(items) > most else "")


def percent(part, whole) -> int:
    return round(100 * part / whole) if whole else 0


def number_word(n: int, what: str) -> str:
    return f"{n} {what}{'' if n == 1 else 's'}"


WALKS = re.compile(r"(?i)(walk|run|fly|swim)")
EFFECT = re.compile(r"(?i)(v?fx|effects?|rings?|shock(wave)?s?|waves?|flash|beams?|cracks?|sparks?|smoke|slash|dust|glow|aura|particles?|trails?|splash|explosion|impact|flames?|fire|embers?|puff|lightning|bolt|halo|swirl|debris|drops?)")
STEM = re.compile(r"[\d_ -]+$")


@dataclass
class Branch:
    """One group of a model: how many cubes lie in it, what hangs on it, and whether a clip moves it."""
    name: str
    cubes: int
    moved: bool
    children: list


def tree_of(model: dict) -> list[Branch]:
    data = {g.get("uuid"): g for g in model.get("groups") or [] if isinstance(g, dict)}
    moved = {key for clip in clips_of(model) for key, animator in (clip.get("animators") or {}).items() if isinstance(animator, dict) and animator.get("keyframes")}
    grow = lambda nodes: [Branch(str(n.get("name") or data.get(n.get("uuid"), {}).get("name") or ""), sum(isinstance(c, str) for c in n.get("children") or []), n.get("uuid") in moved, grow(n.get("children") or []))
                          for n in nodes or [] if isinstance(n, dict)]
    return grow(model.get("outliner"))


def branches(tree: list[Branch]):
    for branch in tree:
        yield branch
        yield from branches(branch.children)


def wrappers(tree: list[Branch]) -> list[str]:
    """Empty groups around the whole model that no clip moves, from the outside in."""
    out, tops = [], [b for b in tree if not re.search(r"(?i)hitbox|shadow", b.name)]
    while len(tops) == 1 and tops[0].children and not tops[0].cubes and not tops[0].moved:
        out.append(tops[0].name)
        tops = tops[0].children
    return out


def state_twins(model: dict) -> list[tuple[str, str]]:
    """Pairs such as slam and slam_burning that last equally long."""
    long = {str(c.get("name", "")): round(float(c.get("length") or 0), 3) for c in clips_of(model) if isinstance(c.get("length"), (int, float))}
    return [(a, b) for a in long for b in long if long[a] and long[a] == long[b] and re.fullmatch(r"[_ ][a-z]+", b[len(a):] if b.startswith(a) else "")]


def check_tree(model: dict, where: str = "") -> list[Finding]:
    """How the model is put together, not how it is called. How often each hint speaks about models of people: references/naming.md."""
    out, add = [], lambda sign, says, better: out.append(Finding(where, "model", sign, says, better))
    tree, clips = tree_of(model), [str(c.get("name", "")) for c in clips_of(model)]
    every, last = list(branches(tree)), lambda name: STEM.sub("", name).split("_")[-1]
    if any(WALKS.match(c) for c in clips) and every and not any("hitbox" in b.name.lower() for b in every):
        add("no hitbox", "a creature without a bone \"hitbox\". A server then has to guess its size, and 96 % of the walking models of people have one.",
            "one cube as large as the body in a top group \"hitbox\", the pivot at eye height; model_kit: m.hitbox(width, height)")
    twins = state_twins(model)
    if len(twins) >= 3:
        add("state twins", f"{len(twins)} clips have a second one of exactly the same length ({some(b for _, b in twins)}).", "a second clip only where the motion differs; what only burns or glows can be one clip, or a texture")
    for row in (tree, *(b.children for b in every)):
        words = list(dict.fromkeys(b.name for b in row if EFFECT.fullmatch(last(b.name))))
        if len({last(w) for w in words}) >= 4 and any(b.children and not EFFECT.fullmatch(last(b.name)) for b in row):
            add("effect row", f"{len(words)} effect pieces lie loose beside the body ({some(words)}).", "one group vfx for them, or hang each one where it is used; model_kit: m.folder(\"vfx\"), m.regroup")
        rows = Counter(STEM.sub("", b.name.lower()) for b in row if b.cubes == 1)
        for stem, n in rows.items():
            if n >= 8:
                add("single cubes", f"{n} groups {stem or 'with a number'} in a row hold one cube each.", "several cubes that move alike in one group; three or four groups are enough for a burst or for rain")
    if len(empty := wrappers(tree)) >= 2:
        add("empty groups", f"{' > '.join(empty)} hold everything and no clip moves them.", "one of them is enough, or none")
    return out


def check_model(model: dict, where: str) -> list[Finding]:
    """The habits of people in .bbmodel files: 92 to 100 % of the cubes are called cube, sides are written out, copies count from 2."""
    out, add = [], lambda sign, says, better="": out.append(Finding(where, "model", sign, says, better))
    bones = [g["name"] for g in groups_of(model) if g["name"]]
    cubes = [str(c.get("name", "")) for c in cubes_of(model)]
    clips = [str(c.get("name", "")) for c in clips_of(model)]
    named = [c for c in cubes if not DEFAULT_CUBE.fullmatch(c)]
    others = set(cubes)
    signs = [c for c in named if cube_tell(c, others)]
    if made_up(cubes):
        add("cubes", f"{len(named)} of {len(cubes)} cubes have a name of their own ({some(signs or named)}). People leave 92 to 100 % at \"cube\" and name the group.",
            "call them cube, and keep a name only where somebody must find a part, such as eye or blade")
    parsed = {b: p for b in bones if (p := parse(b, set(bones)))}
    new = dict(zip(bones, plain_names(bones, hand_of(bones))))
    texts = {"side": ("the side is one letter at the end", 2, "People write it out, 54 % as left_arm, 4 % as arm_l."), "row": ("a row starts at 0", 1, "People start at 1 or leave the first one bare."),
             "angle": ("the name is an angle", 1, "Nobody can guess what turns there."), "grid": ("the name is a place in a grid", 2, "People number the pieces of one thing."),
             "prefix": ("a prefix that only a script understands", 3, "People write the thing itself: ring, smoke, crack."), "word": ("a word only a specialist knows", 1, "People use everyday words."),
             "splinter": ("numbered splinters of a round shape", 1, "Put them into one group.")}
    for sign, (says, least, habit) in texts.items():
        hit = [b for b, p in parsed.items() if sign in p.tells and new[b] != b]
        if len(hit) >= least:
            add(sign, f"{number_word(len(hit), 'group')}: {says} ({some(hit)}). {habit}", some(f"{b} -> {new[b]}" for b in hit))
    long_row = Counter(re.sub(r"_?\d+$", "", b) for b in bones if re.search(r"\d$", b))
    for base, n in long_row.items():
        if n >= 20 and n > .5 * len(bones) and base.lower() not in ("bone", "group", ""):
            add("one row", f"{n} of {len(bones)} groups are one row, {base} with a number. Nobody finds the neck or the tail in it.", "name the parts: neck, body, tail, each with its own count")
    twins = [c for c in clips if c + "2" in clips]
    if len(twins) >= 3 and len(twins) >= .4 * (len(clips) - len(twins)):
        add("twins", f"{len(twins)} clips have a second one with a 2 ({some(t + '2' for t in twins)}). For people attack2 is another attack.", "a second clip only where the motion differs, named after it: " + some(f"{t}_rage" for t in twins))
    skills = [c for c in clips if c.startswith("skill_")]
    if len(skills) >= 2:
        add("skill_", f"{len(skills)} clips begin with skill_ ({some(skills)}). People write what the creature does.", some(f"{s} -> {s[6:]}" for s in skills))
    vague = [c for c in clips if c in VAGUE]
    if len(vague) >= 2:
        add("vague clips", f"the clips {some(vague)} do not say what happens.", "what one sees: fishing, hammer, wave, drum")
    return out + check_tree(model, where)


VAGUE = {"special", "work", "action", "animation", "anim", "greet", "main"}


def check_models(models: dict[str, dict]) -> list[Finding]:
    """Many models side by side: the same skeleton and the same clips everywhere."""
    out, clips, bones = [], {}, {}
    for where, m in models.items():
        c = tuple(sorted({str(a.get("name")) for a in clips_of(m)}))
        if len(c) >= 3:
            clips.setdefault(c, []).append(where)
        b = frozenset(g["name"] for g in groups_of(m))
        if len(b) >= 8:
            bones[where] = b
    for names, files in clips.items():
        if len(files) >= (3 if VAGUE & set(names) else 5) and len(files) > .5 * len(models):
            out.append(Finding(some(files, 3), "model", "same clips", f"{len(files)} models have exactly the clips {', '.join(names)}.", "let every figure do its own thing: the smith hammers, the angler casts"))
    trees = {where: tree for where, m in models.items() if clips_of(m) and len(list(branches(tree := tree_of(m)))) >= 6}
    outer = Counter(name[0].lower() for tree in trees.values() if (name := wrappers(tree)))
    for name, n in outer.items():
        if n >= 3 and n > .5 * len(trees):
            out.append(Finding(some((w for w, tree in trees.items() if [x.lower() for x in wrappers(tree)[:1]] == [name]), 3), "model", "same frame", f"{n} of {len(trees)} models begin with the same empty group {name} that no clip moves.",
                               "let the tree follow from what this creature moves; an outer group only where the whole body is lifted or thrown"))
    files = list(bones)
    same = max(([o for o in files if len(bones[f] & bones[o]) >= .85 * len(bones[f] | bones[o])] for f in files), key=len, default=[])
    if len(same) >= 5 and len(same) > .5 * len(models):
        out.append(Finding(some(same, 3), "model", "same skeleton", f"{len(same)} models have the same groups, down to the last one.", "keep left_arm and head, but name what makes each one different: basket, tail, cape"))
    return out


def check_pack(files: dict[str, bytes | None]) -> list[Finding]:
    """Names of files in resource packs and data packs, score boards, score holders and comments."""
    out = []
    add = lambda where, kind, sign, says, better="": out.append(Finding(where, kind, sign, says, better))
    assets = [f for f in files if "assets/" in f and not f.endswith((".mcmeta", "sounds.json"))]
    stem = lambda f: re.sub(r"\.[a-z.]+$", "", f.rsplit("/", 1)[-1])
    hashes = [f for f in assets if f.endswith((".png", ".json", ".ogg")) and HASH.fullmatch(stem(f))]
    if len(hashes) >= 2:
        add(hashes[0].rsplit("/", 1)[0], "resource pack", "hash", f"{number_word(len(hashes), 'file')} named by a hash ({some(map(stem, hashes), 3)}). In packs that people make this hardly ever happens.", "the page and the thing on it, for example shop_title, shop_button")
    steps = [f for f in assets if "/models/" in f and re.fullmatch(r"[a-z]\d{1,3}", stem(f))]
    if len(steps) >= 8:
        add(steps[0].rsplit("/", 1)[0], "resource pack", "frames", f"{len(steps)} models are a letter and a number ({some(map(stem, steps))}).", "a folder that says so: crossbow/frames/44, or crossbow_reload_3")
    british = [f for f in assets if re.search(r"armour", stem(f))]
    if british:
        add(british[0].rsplit("/", 1)[0], "resource pack", "word", f"{number_word(len(british), 'file')} with armour in the name. The game and 80 of 346 packs write armor.", "armor")
    functions = {f: text_of(b) for f, b in files.items() if f.endswith(".mcfunction")}
    if functions:
        frames = [f for f in functions if re.fullmatch(r"[a-z]\d+", stem(f))]
        if len(frames) >= 10 and len(frames) > .1 * len(functions):
            add(frames[0].rsplit("/", 1)[0], "data pack", "frames", f"{len(frames)} of {len(functions)} functions are a letter and a number ({some(map(stem, frames))}).", "one folder that says what it is: frames/46")
        whole = "\n".join(functions.values())
        scores = sorted(set(re.findall(r"scoreboard objectives add ([\w.:-]+)", whole)))
        short = [o for o in scores if re.search(r"[._][a-z]$", o) or len(o) == 1]
        if len(short) >= 2:
            add("scoreboards", "data pack", "one letter", f"{len(short)} of {len(scores)} objectives end in one letter ({some(short)}). In 30 open data packs none does.", "a word: " + some(o[:-1] + w for o, w in zip(short, ("time", "count", "step", "phase"))))
        holders = Counter(re.findall(r"(?<![\w:/.\"])#[a-z]\d?(?![\w:/.\"-])", whole))
        if len(holders) >= 2:
            add("scoreboards", "data pack", "one letter", f"{len(holders)} score holders are one letter ({some(holders)}). People write words, only 1 % is one letter.", "#temp, #count, #time")
        lines = Counter(line for text in functions.values() for line in set(re.findall(r"(?m)^#[^\n]{25,}", text)))
        often = [(line, n) for line, n in lines.most_common(1) if n >= 8]
        if often:
            add("comments", "data pack", "repeated comment", f"the same comment stands in {often[0][1]} files: \"{often[0][0][:70]}\"", "once, in the function that starts it all")
    return out


def check_configs(files: dict[str, bytes | None]) -> list[Finding]:
    """MythicMobs and item configs: skills, mobs, model ids."""
    out = []
    for path, body in files.items():
        if not path.endswith((".yml", ".yaml")):
            continue
        text = text_of(body)
        keys = re.findall(r"(?m)^([A-Za-z0-9'\"][A-Za-z0-9_'\" -]*):[ \t]*(?:#.*)?\r?$", text)
        keys = [k.strip("'\" ") for k in keys]
        add = lambda sign, says, better="": out.append(Finding(path, "config", sign, says, better))
        hits = [k for k in keys if re.search(r"_(Hit|Zone|Part|Step|Sub)\d+$", k)]
        if len(hits) >= 2:
            add("numbered helpers", f"{len(hits)} skills end in a word and a number ({some(hits)}). People say what the helper does: damage 39 makers, hit 35, tick 32.", some(re.sub(r"_(Hit)(\d+)$", lambda m: "_Damage" + (m[2] if m[2] != "1" else ""), re.sub(r"_(Zone|Part|Step|Sub)(\d+)$", lambda m: "_Area" + (m[2] if m[2] != "1" else ""), h)) for h in hits))
        sizes = [k for k in keys if MEASURE.search(k)] + re.findall(r"\bmid=([a-z_]*mark_[a-z]+_\d+)", text)
        if len(set(sizes)) >= 2:
            add("measures", f"{len(set(sizes))} names are made of sizes ({some(sizes)}).", "the use, with the size in a comment: Golem_Warning_Cone")
        if len(keys) >= 8 and re.search(r"(?m)^\s+(Skills|Type|Conditions|Mechanics):", text):
            shape = Counter("snake_case" if re.fullmatch(r"[a-z0-9]+(_[a-z0-9]+)*", k) else "Capital_Snake" if re.fullmatch(r"[A-Z][A-Za-z0-9]*(_[A-Z0-9][A-Za-z0-9]*)+", k) else "CamelCase" if re.fullmatch(r"([A-Z][a-z0-9]*)+", k) else "camelCase" if re.fullmatch(r"[a-z]+([A-Z][a-z0-9]*)+", k) else "other" for k in keys)
            top, n = shape.most_common(1)[0]
            if n < .5 * len(keys):
                add("mixed", f"the names in this file follow {len(shape)} styles ({', '.join(f'{k} {v}' for k, v in shape.most_common(3))}). The middle maker keeps one in 92 % of his skills.", f"one style, for example {top}")
        comments = re.findall(r"(?m)#\s+([^\n]+)$", text)
        if len(comments) >= 6 and sum(len(c.split()) > 10 and c.rstrip().endswith(".") for c in comments) > .6 * len(comments):
            add("comments", f"{len(comments)} comments, most of them long sentences.", "three to seven words: a heading, or a hint at a number that may be changed, such as # damage")
    return out


STORY = {"at", "near", "here", "ahead", "fresh", "own", "spot", "middle", "told", "whole", "beat", "alike", "yonder"}


def check_plugin(files: dict[str, bytes | None]) -> list[Finding]:
    """Plugin source: verbs for methods, words of the trade for variables, a role in the name of a class."""
    out, methods, bare, variables, classes, sentences, remarks = [], 0, [], [], [], 0, 0
    java = {f: text_of(b) for f, b in files.items() if f.endswith((".java", ".kt")) and "/test/" not in f}
    if len(java) < 2 and sum(map(len, java.values())) < 1500:
        return out
    for text in java.values():
        remarks += len(found := re.findall(r"(?m)//\s*(\S[^\n]*)$", text))
        sentences += sum(len(c.split()) > 7 and c.rstrip().endswith(".") for c in found)
        code = re.sub(r'"(?:\\.|[^"\\\n])*"|/\*.*?\*/|//[^\n]*', "", text, flags=re.S)
        record = set(re.findall(r"\brecord\s+(\w+)", code))
        classes += [c for c in re.findall(r"\b(?:class|interface|enum)\s+([A-Z]\w*)", code)]
        names = re.findall(r"(?m)^\s+(?:(?:public|private|protected|static|final|synchronized)\s+)+[\w<>\[\], ?.]+?\s+([a-z]\w*)\s*\(", code)
        if not record:
            methods += len(names)
            bare += [n for n in names if not re.search(r"[A-Z]", n) and n not in ("main", "run", "tick", "load", "save", "start", "stop", "reload", "reset", "close", "open", "update", "render", "create", "build", "add", "remove", "get", "set", "apply",
                     "execute", "register", "send", "accept", "test", "clear", "spawn", "handle", "init", "parse", "read", "write", "check", "show", "hide", "give", "of", "from", "equals", "compute", "cancel", "schedule", "draw", "play", "find", "teleport", "damage", "shoot", "attack")]
        variables += re.findall(r"\b(?:var|int|double|float|long|boolean|String|[A-Z]\w*(?:<[^;=()]*>)?)\s+([a-z]\w*)\s*[=;:]", code)
    where = min(java, key=len).rsplit("/", 1)[0] if java else "source"
    if methods >= 20 and len(bare) > .4 * methods:
        out.append(Finding(where, "plugin", "methods", f"{len(bare)} of {methods} methods are one word without a verb ({some(bare)}). In 38 open plugins 15 % are one word.", "a verb first: getGround, isFlat, sendAnswer; short names are fine in a record"))
    story = [v for v in variables if v in STORY]
    if len(story) >= 5 and len(set(story)) >= 3:
        out.append(Finding(where, "plugin", "variables", f"{len(story)} variables read like a story ({some(story)}).", "location, nearby, target, center, result"))
    single = [c for c in classes if len(re.findall(r"[A-Z][a-z0-9]*", c)) == 1]
    if len(classes) >= 8 and len(single) > .3 * len(classes):
        out.append(Finding(where, "plugin", "classes", f"{len(single)} of {len(classes)} classes are one word ({some(single)}). In open plugins 7 % are.", "thing and role: QuestManager, BossListener, ArenaCommand"))
    if remarks >= 20 and sentences > .5 * remarks:
        out.append(Finding(where, "plugin", "comments", f"{sentences} of {remarks} comments are whole sentences. In open plugins one in ten ends with a full stop.", "about seven words, and only where the code does not say it"))
    return out


def check_places(files: dict[str, bytes | None]) -> list[Finding]:
    """Places of a map, warps and regions: what a player has to type."""
    out = []
    for path, body in files.items():
        names = []
        if path.endswith(".json") and b'"marks"' in (body or b""):
            data = json_of(body)
            names = list(data["marks"]) if isinstance(data, dict) and isinstance(data.get("marks"), dict) else []
        elif re.search(r"(^|/)(regions|warps?)\.ya?ml$", path):
            text = text_of(body)
            block = re.search(r"(?ms)^(?:regions|warps):\s*\n(.*?)(?=^\S|\Z)", text)
            depth = re.match(r"\s+", block[1]) if block and block[1].strip() else None
            names = re.findall(rf"(?m)^{depth[0]}(['\"]?[^\s'\"#][^:\n]*?['\"]?):", block[1]) if depth else []
            names = [n.strip("'\"") for n in names]
        if len(names) < 2:
            continue
        odd = [n for n in names if re.search(r"[/' ]", n) or re.search(r"-?\d+[ _,]+-?\d+", n)]
        if len(odd) >= 2:
            plain = lambda n: re.sub(r"[^a-z0-9]+", "_", re.sub(r"'s?\b", "", re.sub(r"\s*\bat -?\d+[ ,]+-?\d+", "", n.lower()))).strip("_")
            out.append(Finding(path, "map", "places", f"{len(odd)} of {len(names)} places have slashes, spaces, apostrophes or coordinates ({some(odd)}). A player has to type them.", some(f"{n} -> {plain(n)}" for n in odd)))
        zero = [n for n in names if re.search(r"_0$", n)]
        if len(zero) >= 2:
            out.append(Finding(path, "map", "row", f"{len(zero)} rows of places start at 0 ({some(zero)}).", "village_house_01, village_house_02"))
    return out


def check(target) -> dict:
    """Everything about one file, folder or zip: {"findings": [...], "seen": {...}}."""
    files = read(Path(target))
    models, broken = {}, []
    for name, body in files.items():
        if name.endswith(".bbmodel"):
            model = json_of(body)
            if isinstance(model, dict):
                models[name] = model
            else:
                broken.append(name)
    out = [f for name, m in models.items() for f in check_model(m, name)]
    out += check_models(models) + check_pack(files) + check_configs(files) + check_plugin(files) + check_places(files)
    kinds = {"models": len(models), "functions": sum(f.endswith(".mcfunction") for f in files), "pack files": sum("assets/" in f for f in files), "configs": sum(f.endswith((".yml", ".yaml")) for f in files), "source files": sum(f.endswith((".java", ".kt")) for f in files)}
    return {"findings": out, "seen": {k: v for k, v in kinds.items() if v}, "files": len(files), "unreadable": broken}


# ================================================================ rename
@dataclass
class Plan:
    """What a renaming would do. Nothing is written before write()."""
    root: Path
    rows: list = field(default_factory=list)          # (what, old, new, where)
    texts: dict = field(default_factory=dict)         # path -> new content
    moves: list = field(default_factory=list)         # (path, new path)
    unsure: list = field(default_factory=list)        # sentences
    before: dict = field(default_factory=dict)        # path -> content when the plan was made

    def body(self, path: Path) -> bytes:
        if path not in self.before:
            self.before[path] = path.read_bytes()
        return self.texts.get(path, self.before[path])

    def put(self, path: Path, body: bytes) -> None:
        if body != self.body(path):
            self.texts[path] = body

    def __bool__(self):
        return bool(self.texts or self.moves)

    def list(self, most: int = 60) -> str:
        rows = list(dict.fromkeys(self.rows))
        same = Counter((what, new, where) for what, old, new, where in rows if what == "cube")
        lines = [f"  {what:<10} {old} -> {new}   ({where})" for what, old, new, where in rows if what != "cube"]
        lines = lines[:most] + ([f"  ... and {len(lines) - most} more"] if len(lines) > most else [])
        lines += [f"  {'cubes':<10} {n} names -> {new}   ({where})" for (_, new, where), n in same.items()]
        return "\n".join(lines + [f"  not changed, look yourself: {u}" for u in dict.fromkeys(self.unsure)])


MARK_FOLDER = ".names-undo"


def store(root: Path) -> Path:
    """Where copies go. Beside a pack or a plugin, not inside it, so that they are never shipped."""
    return root.parent / f"{MARK_FOLDER}-{root.name}" if any((root / f).exists() for f in ("pack.mcmeta", "plugin.yml", "assets", "data")) else root / MARK_FOLDER


def write(plan: Plan) -> Path:
    """Keeps a copy of every file it touches, then writes and moves. If something fails half way, everything goes back."""
    for path, body in plan.before.items():
        if path.read_bytes() != body:
            raise Stop(f"{path} was changed while the list was made. Start again.")
    names = [new for _, new in plan.moves]
    clash = next((n for n in names if n.exists() and n not in {a for a, _ in plan.moves}), None)
    if clash or len(set(names)) < len(names):
        raise Stop(f"{clash or 'Two files'} would be overwritten. Choose another name.")
    folder = store(plan.root)
    keep = folder / f"{max([int(f.name) for f in folder.glob('*') if f.name.isdigit()] or [0]) + 1:03d}"
    rel = lambda p: p.relative_to(plan.root).as_posix()
    touched = list(dict.fromkeys([*plan.texts, *(a for a, _ in plan.moves)]))
    for path in touched:
        copy = keep / "files" / rel(path)
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, copy)
    digest = lambda b: hashlib.sha256(b).hexdigest()
    to = dict(plan.moves)
    log = {"when": time.strftime("%Y-%m-%d %H:%M"), "root": str(plan.root), "files": [{"was": rel(p), "now": rel(to.get(p, p)), "sha": digest(plan.texts.get(p) or p.read_bytes())} for p in touched]}
    (keep / "names.json").write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        for path, body in plan.texts.items():
            path.write_bytes(body)
        for a, _ in plan.moves:                                    # two steps, so that two files can swap their names
            a.rename(a.with_name(a.name + ".moving"))
        for a, b in plan.moves:
            b.parent.mkdir(parents=True, exist_ok=True)
            a.with_name(a.name + ".moving").rename(b)
    except OSError as e:
        _back(plan.root, keep, log)
        raise Stop(f"{e}. Nothing was changed.") from None
    return keep


def _back(root: Path, keep: Path, log: dict) -> None:
    for entry in log["files"]:
        now, half = root / entry["now"], root / (entry["was"] + ".moving")
        half.unlink(missing_ok=True)
        if entry["now"] != entry["was"] and now.exists():
            now.unlink()
            for folder in now.parents:
                if folder == root or any(folder.iterdir()):
                    break
                folder.rmdir()
    for entry in log["files"]:
        was = root / entry["was"]
        was.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(keep / "files" / entry["was"], was)


def undo(target, force: bool = False) -> list[str]:
    """Takes the last renaming in this folder back. Refuses if one of the files was edited since."""
    target = Path(target).absolute()
    start = target if target.is_dir() else target.parent
    for root in (start, *start.parents):
        steps = sorted(f for f in store(root).glob("*") if (f / "names.json").is_file()) if store(root).is_dir() else []
        if steps:
            break
    else:
        raise Stop(f"No renaming is remembered for {target}.")
    keep = steps[-1]
    log = json.loads((keep / "names.json").read_text(encoding="utf-8"))
    edited = [e["now"] for e in log["files"] if not (root / e["now"]).is_file() or hashlib.sha256((root / e["now"]).read_bytes()).hexdigest() != e["sha"]]
    if edited and not force:
        raise Stop(f"Edited since the renaming: {some(edited)}. undo --force would lose those edits.")
    _back(root, keep, log)
    shutil.rmtree(keep)
    if not any(store(root).iterdir()):
        store(root).rmdir()
    return [e["was"] for e in log["files"]]


MODEL_KINDS = {"bones": "bone", "cubes": "cube", "animations": "animation", "textures": "texture"}
KEY_OF = {"animation": r"[\w-]*(?:clip|anim|state|idle|walk)[\w-]*", "bone": r"[\w-]*(?:bone|part|group|locator|skip|mount|seat|limb)[\w-]*"}
LINE_OF = {"animation": r"(?i)anim|clip|state|play|motion", "bone": r"(?i)bone|part|group|limb|locator"}
INLINE = {"animation": r"(?:s|state|a|anim|animation|clip|n|name)", "bone": r"(?:p|part|pid|partid|bone|b|parent)"}


def model_ids(path: Path, model: dict) -> set[str]:
    return {i for i in (path.stem, str(model.get("name") or ""), str(model.get("model_identifier") or "")) if i}


def json_sure(data, old: str, key: str, under: bool = False) -> tuple[int, int]:
    """How often a word stands below a fitting key, and how often elsewhere."""
    yes = no = 0
    for k, v in data.items() if isinstance(data, dict) else ((None, v) for v in data) if isinstance(data, list) else ():
        fits = under or k is not None and re.fullmatch(f"(?i){key}", str(k)) is not None
        if k == old:
            yes, no = yes + under, no + (not under)
        if v == old:
            yes, no = yes + fits, no + (not fits)
        elif isinstance(v, (dict, list)):
            a, b = json_sure(v, old, key, fits)
            yes, no = yes + a, no + b
    return yes, no


def uses(plan: Plan, files: list[Path], renamed: dict[str, dict[str, str]], ids: set[str], rivals: dict[str, set[str]]) -> None:
    """Changes the calls of clips and bones in configs and code. Only where the place says what it is; other places are named."""
    pairs = {(kind, old): new for kind in ("animation", "bone") for old, new in renamed.get(kind, {}).items()}
    if not pairs:
        return
    word = re.compile(r"(?<![\w])(?:" + "|".join(map(re.escape, sorted({o for _, o in pairs}, key=len, reverse=True))) + r")(?![\w])")
    for file in files:
        if file.suffix.lower() not in TEXT or file.stat().st_size > MOST_BYTES:
            continue
        text = text_of(plan.body(file))
        if not word.search(text):
            continue
        where = file.relative_to(plan.root).as_posix()
        mine = any(re.search(rf"(?i)(?<![a-z0-9]){re.escape(i)}(?![a-z0-9])", text) or i.lower() == file.stem.lower() for i in ids)
        data = json_of(plan.body(file)) if file.suffix.lower() == ".json" else None
        for kind in ("animation", "bone"):
            todo, count = {o: n for (k, o), n in pairs.items() if k == kind}, Counter()
            if not todo:
                continue
            for old in [o for o in todo if re.search(rf"(?<![\w]){re.escape(o)}(?![\w])", text)]:
                rival = [m for m, has in rivals.items() if old in has and re.search(rf"(?i)(?<![a-z0-9]){re.escape(m)}(?![a-z0-9])", text)]
                if not mine or rival:
                    if kind == "animation" or f'"{old}"' in text:
                        plan.unsure.append(f"{old} in {where}" + (f", which also speaks of {some(rival)}" if rival else ", which does not name this model"))
                    todo.pop(old)
                elif data is not None:                              # first "clip": "roar", then lists and keys, if nothing else has this word
                    text, n = re.subn(rf'("(?i:{KEY_OF[kind]})"\s*:\s*"){re.escape(old)}(?=")', lambda m: m[1] + todo[old], text)
                    count[old] += n
                    yes, no = json_sure(json_of(text.encode()), old, KEY_OF[kind])
                    if yes and not no:
                        continue
                    if yes or no and not n:
                        plan.unsure.append(f"\"{old}\" in {where}")
                    if not n:
                        todo.pop(old)
            if not todo:
                continue
            any_of = "(" + "|".join(map(re.escape, sorted(todo, key=len, reverse=True))) + ")"

            def new(m):
                count[m[2]] += 1
                return m[1] + todo[m[2]]

            if data is not None:
                sure = [old for old in todo if (found := json_sure(json_of(text.encode()), old, KEY_OF[kind]))[0] and not found[1]]
                changed = re.sub(rf"(\")({'|'.join(map(re.escape, sure))})(?=\")", new, text) if sure else text
            elif file.suffix.lower() in (".yml", ".yaml"):
                lines = []
                for line in text.split("\n"):
                    if re.search(r"(?i)(state|anim|model|part|bone|limb|mount)\w*\s*\{", line):
                        line = re.sub(rf"(?i:([{{;]\s*{INLINE[kind]}\s*=\s*[\"']?)){any_of}(?=[\"']?\s*[;}}])", new, line)
                    lines.append(re.sub(rf"^(\s*-?\s*[\"']?(?i:{KEY_OF[kind]})[\"']?\s*:\s*[\"']?){any_of}(?=[\"']?\s*(?:#.*)?$)", new, line))
                changed = "\n".join(lines)
            else:
                changed = "\n".join(re.sub(rf"([\"']){any_of}(?=[\"'])", new, line) if re.search(LINE_OF[kind], line) else line for line in text.split("\n"))
                for old in todo:
                    if re.search(rf"[\"']{re.escape(old)}[\"']", changed):
                        plan.unsure.append(f"\"{old}\" in {where}")
            for old, n in count.items():
                plan.rows.append((kind, old, todo[old], f"{n}x in {where}"))
            text = changed
        plan.put(file, text.encode("utf-8"))


def glow(name: str) -> bool:
    """Pictures whose name ends in _e light up: the ending has to stay."""
    return re.sub(r"\.png$", "", name).endswith("_e")


def plan_model(path: Path, root: Path, wanted: dict | None, hand: Hand | None = None) -> Plan:
    """wanted: {"bones": {old: new}, ...}; None: names by the rules of this file."""
    plan, where = Plan(root), path.relative_to(root).as_posix()
    model = json_of(plan.body(path))
    if not isinstance(model, dict) or not isinstance(model.get("elements"), list):
        raise Stop(f"{path.name} is not a Blockbench model.")
    groups, cubes, clips = groups_of(model), cubes_of(model), clips_of(model)
    bones, boxes, names = [g["name"] for g in groups], [str(c.get("name", "")) for c in cubes], [str(c.get("name", "")) for c in clips]
    pictures = [t for t in model.get("textures") or [] if isinstance(t, dict)]
    if wanted is None:
        new_bones = plain_names(bones, hand_of(bones, hand or USUAL))
        new_boxes = plain_cubes(boxes, new_bones, all_of_them=made_up(boxes))
        skills = [n for n in names if n.startswith("skill_")]
        strip = {n: n[6:] for n in skills if len(skills) > 1 and n[6:] and n[6:] not in names}
        new_clips = [strip.get(n, n) for n in names]
        new_pictures = [str(t.get("name", "")) if not HASH.fullmatch(str(t.get("name", "")).split(".")[0]) else f"{path.stem}{k or ''}.png" for k, t in enumerate(pictures)]
    else:
        get = lambda kind, name: wanted.get(kind, {}).get(name, name)
        new_bones, new_boxes, new_clips = [get("bones", b) for b in bones], [get("cubes", b) for b in boxes], [get("animations", n) for n in names]
        new_pictures = [get("textures", str(t.get("name", ""))) for t in pictures]
    fixed = [b for b, n in zip(bones, new_bones) if b != n and KEEP.fullmatch(b) and not (b.lower() in ("head", "jaw", "root", "cape"))]
    fixed += [b for b, n in zip(bones, new_bones) if b != n and (p := next((p for p in OPEN if b.startswith(p)), "")) and not n.startswith(p)]
    fixed += [str(t.get("name")) for t, n in zip(pictures, new_pictures) if glow(str(t.get("name", ""))) and not glow(n)]
    if fixed:
        raise Stop(f"{some(fixed)}: a plugin or a script looks for this name or its beginning, so that part stays.")
    for what, before, after in (("group", bones, new_bones), ("animation", names, new_clips)):
        double = [n for n, k in Counter(after).items() if k > max(1, Counter(before)[n])]
        if double:
            raise Stop(f"Two {what}s would be called {some(double)}. Choose another name for one of them.")
    done = set_bones(model, new_bones)
    plan.rows += [("group", a, b, where) for a, b in done]
    for cube, a, b in zip(cubes, boxes, new_boxes):
        if a != b:
            cube["name"] = b
            plan.rows.append(("cube", a, b, where))
    changed = {}
    for clip, a, b in zip(clips, names, new_clips):
        if a != b:
            clip["name"], changed[a] = b, b
            plan.rows.append(("animation", a, b, where))
    for controller in model.get("animation_controllers") or []:
        for state in controller.get("states") or [] if isinstance(controller, dict) else []:
            for entry in state.get("animations") or [] if isinstance(state, dict) else []:
                for key in ("name", "key"):
                    if isinstance(entry, dict) and entry.get(key) in changed:
                        entry[key] = changed[entry[key]]
    for picture, b in zip(pictures, new_pictures):
        if picture.get("name") != b:
            plan.rows.append(("texture", str(picture.get("name")), b, where))
            picture["name"] = b
    if not plan.rows:
        return plan
    raw = text_of(plan.before[path])
    style = {"indent": "\t" if re.match(r"\{\r?\n\t", raw) else len(re.match(r"\{\r?\n( +)", raw)[1])} if re.match(r"\{\r?\n[ \t]", raw) else {"separators": (",", ":")}
    plan.put(path, json.dumps(model, ensure_ascii=False, **style).encode("utf-8"))
    files = [f for f in listed(root) if f != path]
    rivals = {}
    for other in files:
        if other.suffix == ".bbmodel" and other.stat().st_size <= MOST_MODEL and other.stem != path.stem:
            m = json_of(other.read_bytes())
            if isinstance(m, dict):
                rivals[other.stem] = {str(a.get("name")) for a in clips_of(m)} | {g["name"] for g in groups_of(m)}
    uses(plan, files, {"animation": changed, "bone": dict(done)}, model_ids(path, model), rivals)
    return plan


PACK_KINDS = {"textures": ("assets", "textures", (".png",)), "models": ("assets", "models", (".json",)), "items": ("assets", "items", (".json",)), "sounds": ("assets", "sounds", (".ogg",)), "functions": ("data", "function", (".mcfunction",))}


def pack_entries(files: list[Path], root: Path) -> dict[str, dict[str, Path]]:
    """{"textures": {"ns:item/sword": path}} for every pack below root."""
    out = {k: {} for k in PACK_KINDS}
    for f in files:
        parts = f.relative_to(root).parts
        for kind, (top, folder, ends) in PACK_KINDS.items():
            if f.suffix in ends and top in parts:
                at = parts.index(top)
                if len(parts) > at + 3 and parts[at + 2] in (folder, folder + "s" if kind == "functions" else folder):
                    out[kind][f"{parts[at + 1]}:{'/'.join(parts[at + 3:])[:-len(f.suffix)]}"] = f
    return out


def pack_auto(entries: dict[str, dict[str, Path]], files: list[Path], root: Path) -> dict[str, dict[str, str]]:
    """Hash names get the name of the file that shows them; packs of our own scripts get their table."""
    out = {k: {} for k in PACK_KINDS}
    users = {f: text_of(f.read_bytes()) for f in files if f.suffix == ".json" and f.stat().st_size <= MOST_BYTES}
    for kind in ("textures", "sounds"):
        taken = set(entries[kind])
        for id in sorted(entries[kind]):
            ns, _, rest = id.partition(":")
            folder, _, name = rest.rpartition("/")
            if not HASH.fullmatch(name):
                continue
            shown = [f.stem for f, text in users.items() if id in text or f"{ns}:{rest}.png" in text]
            base = shown[0] if len(set(shown)) == 1 and not HASH.fullmatch(shown[0]) else "picture" if kind == "textures" else "sound"
            new = next(n for k in range(1, 9999) if (n := f"{ns}:{folder + '/' if folder else ''}{base}{f'_{k}' if k > 1 else ''}") not in taken)
            out[kind][id] = new
            taken.add(new)
    for ns in {i.split(":")[0] for i in entries["functions"]}:
        names = [i.split(":", 1)[1] for i in entries["functions"] if i.startswith(ns + ":")]
        kind = "hands" if any(re.fullmatch(r"[^/]+/go/draw", n) for n in names) else "crate" if {"heir", "dress"} <= set(names) else "clip" if {"adopt", "sweep/root"} <= set(names) else "cutscene" if {"adopt", "home/go"} <= set(names) else None
        if kind:
            models = [i.split(":", 1)[1] for i in entries["models"] if i.startswith(ns + ":")]
            table = table_for(kind, ns, names, models)
            for sort in ("functions", "models"):
                out[sort].update({f"{ns}:{a}": f"{ns}:{b}" for a, b in table[sort].items()})
            # The score boards stay: a server that runs the pack has values under these names.
    return out


def plan_pack(root: Path, wanted: dict | None) -> Plan:
    """Files of a resource pack or data pack with everything that points to them, also in configs and code below root."""
    plan, files = Plan(root), listed(root)
    entries = pack_entries(files, root)
    if not any(entries.values()):
        raise Stop(f"{root} holds no textures, models, sounds or functions. Give a .bbmodel file or a pack folder; unpack a zip first.")
    if wanted is None:
        table = pack_auto(entries, files, root)
    else:
        table, spaces = {k: {} for k in PACK_KINDS}, sorted({i.split(":")[0] for e in entries.values() for i in e})
        for sort, pairs in wanted.items():
            for old, new in pairs.items():
                full = lambda n, of: n if ":" in n else f"{of}:{n}"
                hits = [(kind, i) for kind in ([sort] if sort in PACK_KINDS else PACK_KINDS) for i in ([old] if ":" in old else [f"{s}:{old}" for s in spaces]) if i in entries[kind]]
                if not hits:
                    raise Stop(f"The pack has nothing called {old}.")
                if len({k for k, _ in hits}) > 1 and sort not in PACK_KINDS:
                    raise Stop(f"{old} is the name of {' and '.join(sorted({k for k, _ in hits}))}. Say which: {{\"textures\": {{\"{old}\": \"{new}\"}}}}")
                for kind, i in hits:
                    table[kind][i] = full(new, i.split(":")[0])
    for old, new in list(table["textures"].items()):
        if glow(old) and not glow(new):
            raise Stop(f"{old}: _e marks the glowing layer, so the new name must end in _e too.")
        if old + "_e" in entries["textures"]:                      # the glow goes with its picture
            table["textures"].setdefault(old + "_e", new + "_e")
    for kind, pairs in table.items():
        for old, new in pairs.items():
            if old.startswith("minecraft:") or new.startswith("minecraft:"):
                raise Stop(f"{old}: names in minecraft: belong to the game.")
            if not re.fullmatch(r"[a-z0-9_.-]+:[a-z0-9_./-]+", new) or ".." in new:
                raise Stop(f"{new}: a file name in a pack may hold a-z, 0-9, _ - . and /")
            if new.split(":")[0] != old.split(":")[0]:
                raise Stop(f"{old}: another namespace is a move between packs, not a renaming.")
            if new in entries[kind] and new not in pairs:
                raise Stop(f"{new} exists already.")
            path, rest = entries[kind][old], old.split(":", 1)[1]
            base = path.parents[rest.count("/")]
            to = base / f"{new.split(':', 1)[1]}{path.suffix}"
            plan.moves.append((path, to))
            plan.rows.append((kind[:-1], old, new, path.relative_to(root).as_posix()))
            meta = path.with_name(path.name + ".mcmeta")
            if meta.is_file():
                plan.moves.append((meta, to.with_name(to.name + ".mcmeta")))
        if len(set(pairs.values())) < len(pairs):
            raise Stop("Two files would get the same name.")
    for path, _ in plan.moves:
        plan.body(path)
    if plan.moves:
        for file in files:
            if file.suffix.lower() in TEXT and file.stat().st_size <= MOST_BYTES:
                text = text_of(plan.body(file))
                new = point_to(text, table, file.relative_to(root).as_posix())
                if new != text:
                    plan.put(file, new.encode("utf-8"))
                    plan.rows.append(("uses", file.name, "new names", file.relative_to(root).as_posix()))
    return plan


def point_to(text: str, table: dict, where: str) -> str:
    """New ids in one file. A model and a texture may share a name, so the place decides which one is meant."""
    def swap(pairs, end=""):
        return lambda m: m[1] + (pairs[m[2]] if m[2] in pairs else pairs["minecraft:" + m[2]] if "minecraft:" + m[2] in pairs else m[2]) + m[3]
    ident = r"([a-z0-9_.-]+:[a-z0-9_./-]+?|[a-z0-9_./-]+?)"
    name = where.rsplit("/", 1)[-1]
    if table["functions"]:
        new = lambda m: m[1] + table["functions"].get(m[2], m[2])
        text = re.sub(rf"{FUNCTION}([a-z0-9_.-]+:[a-z0-9_./-]+)(?![a-z0-9_./$-])", new, text, flags=re.M)
        if re.search(r"/tags/functions?/", where):
            text = re.sub(r"(\")([a-z0-9_.-]+:[a-z0-9_./-]+)(?=\")", new, text)
    if name.endswith(".json"):
        if table["textures"]:
            inner = lambda m: re.sub(rf"(:\s*\"){ident}(\")", swap(table["textures"]), m[0])
            text = re.sub(r"\"textures\"\s*:\s*\{[^{}]*\}", inner, text)
            text = re.sub(rf"(\"(?:file|resource|sprite|texture)\"\s*:\s*\"){ident}((?:\.png)?\")", swap(table["textures"]), text)
        if table["models"]:
            text = re.sub(rf"(\"(?:model|parent|base)\"\s*:\s*\"){ident}(\")", swap(table["models"]), text)
        if table["sounds"] and name == "sounds.json":
            text = re.sub(rf"([\[,:]\s*\"){ident}(\"\s*[,\]}}])", swap(table["sounds"]), text)
    if table["items"]:
        text = re.sub(rf"(item[_-]model\\?[\"']?\s*[=:]\s*\\?[\"']?){ident}(?![a-z0-9_./-])()", swap(table["items"]), text)
    return text


def read_map(text: str) -> dict[str, dict[str, str]]:
    """names.json or "old=new,old2=new2" -> {"bones": {...}} or {"any": {...}}."""
    if text.endswith(".json"):
        data = json.loads(Path(text).read_text(encoding="utf-8-sig"))
    else:
        rows = [r.split("=") for r in text.split(",") if r.strip()]
        if not rows or any(len(r) != 2 or not r[0].strip() or not r[1].strip() for r in rows):
            raise Stop("--map takes a .json file or old=new,old2=new2")
        data = {a.strip(): b.strip() for a, b in rows}
    if not isinstance(data, dict) or not data:
        raise Stop("The map is empty.")
    nested = {k: v for k, v in data.items() if isinstance(v, dict)}
    flat = {k: str(v) for k, v in data.items() if not isinstance(v, dict)}
    return {**nested, **({"any": flat} if flat else {})}


def plan_for(target, names: dict | None = None, inside=None) -> Plan:
    """The renaming of a model or a pack folder. names: see read_map; None: automatic."""
    target = Path(target).absolute()
    if not target.exists():
        raise Stop(f"There is nothing at {target}.")
    if target.is_dir():
        models = [f for f in listed(target) if f.suffix == ".bbmodel"]
        if not any(pack_entries(listed(target), target).values()) and models:
            raise Stop(f"{target} holds {number_word(len(models), 'model')}. Rename one after the other: rename {models[0].name} --in {target}")
        return plan_pack(target, names)
    if target.suffix != ".bbmodel":
        raise Stop(f"{target.name}: rename works on .bbmodel files and on pack folders. A zip has to be unpacked first.")
    root = Path(inside).absolute() if inside else project_root(target.parent) or target.parent
    if root not in target.parents:
        raise Stop(f"{target} does not lie in {root}.")
    if names is not None and "any" in names:                       # sort plain pairs by what the model has
        model = json_of(target.read_bytes()) or {}
        have = {"bones": {g["name"] for g in groups_of(model)}, "animations": {str(a.get("name")) for a in clips_of(model)}, "cubes": {str(c.get("name")) for c in cubes_of(model)}, "textures": {str(t.get("name")) for t in model.get("textures") or []}}
        names = {k: dict(v) for k, v in names.items()}
        for old, new in names.pop("any").items():
            kinds = [k for k in ("bones", "animations", "textures") if old in have[k]] or [k for k in ("cubes",) if old in have[k]]
            if not kinds:
                raise Stop(f"{target.name} has nothing called {old}.")
            if len(kinds) > 1:
                raise Stop(f"{old} is a name of {' and '.join(kinds)}. Say which: {{\"{kinds[0]}\": {{\"{old}\": \"{new}\"}}}}")
            names.setdefault(kinds[0], {})[old] = new
    if names is not None and (strange := set(names) - set(MODEL_KINDS)):
        raise Stop(f"Unknown kind {some(strange)}; a model has {', '.join(MODEL_KINDS)}.")
    return plan_model(target, root, names, pick(seed_of(target)))


# ================================================================ command line
def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check", help="what reads like the output of a tool")
    p.add_argument("target", type=Path)
    p.add_argument("--json", action="store_true")
    p.add_argument("--all", action="store_true", help="every hint, not only the first 30")
    p = sub.add_parser("rename", help="new names, everywhere they are used")
    p.add_argument("target", type=Path)
    how = p.add_mutually_exclusive_group(required=True)
    how.add_argument("--map", help="names.json or old=new,old2=new2")
    how.add_argument("--auto", action="store_true", help="only names that show a sign of a generator")
    p.add_argument("--in", dest="inside", type=Path, help="folder in which configs and code use the model (default: the project, else the folder of the file)")
    p.add_argument("--yes", action="store_true", help="write; without it only the list is shown")
    p = sub.add_parser("undo", help="take the last renaming back")
    p.add_argument("target", type=Path)
    p.add_argument("--force", action="store_true", help="also if files were edited since")
    p = sub.add_parser("words", help="plain names for typical things")
    p.add_argument("kind", nargs="?", default="")
    p = sub.add_parser("style", help="how a project writes sides and copies")
    p.add_argument("project", type=Path)
    a = parser.parse_args(argv)
    try:
        if a.command == "check":
            result = check(a.target)
            if a.json:
                print(json.dumps({**result, "findings": [f.as_dict() for f in result["findings"]]}, indent=1, ensure_ascii=False))
                return 0
            print(f"{a.target}: {number_word(result['files'], 'file')}" + (f" ({', '.join(f'{v} {k}' for k, v in result['seen'].items())})" if result["seen"] else ""))
            for name in result["unreadable"]:
                print(f"{name}: not readable as a model")
            shown = result["findings"] if a.all else result["findings"][:30]
            for f in shown:
                print(f)
            if len(shown) < len(result["findings"]):
                print(f"... and {len(result['findings']) - len(shown)} more, see them with --all")
            print(f"{number_word(len(result['findings']), 'hint')}. A hint is no error: change what makes the file easier to work with." if result["findings"] else "Nothing that reads like the output of a tool.")
        elif a.command == "rename":
            plan = plan_for(a.target, None if a.auto else read_map(a.map), a.inside)
            if not plan:
                print("Nothing to rename." + (f"\n{plan.list()}" if plan.unsure else ""))
                return 0
            print(plan.list())
            if not a.yes:
                print("Nothing is written yet. Add --yes to do it.")
                return 0
            keep = write(plan)
            print(f"Done. The files from before lie in {keep}. Back again: names_kit.py undo {a.target}")
        elif a.command == "undo":
            print(f"Back to the old names: {some(undo(a.target, a.force), 8)}")
        elif a.command == "style":
            hand = pick(seed_of(a.project / "x"))
            print(f"sides: {hand.name('arm', ('left',))}, {hand.name('leg', ('front', 'left'))}; copies: {', '.join(hand.name('tail', (), n, True) for n in (1, 2, 3))}; {hand.first} side first")
        else:
            found = words(a.kind)
            if a.kind and not found:
                raise Stop(f"No list for {a.kind}. There is one for {', '.join(WORDS)}.")
            print("\n".join(f"{k}: {' '.join(v)}" for k, v in found.items()) if a.kind else "Lists: " + ", ".join(WORDS))
    except (Stop, OSError, ValueError) as e:
        print(f"names_kit: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

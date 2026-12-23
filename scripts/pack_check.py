#!/usr/bin/env python3
"""Check a Minecraft Java 1.21.11 resource pack or data pack before the game does.

    python pack_check.py mypack.zip                          # folder or zip, kind is detected
    python pack_check.py resources.zip --with data.zip       # also check what one half names in the other
    python pack_check.py mypack --vanilla client.jar         # also check references to vanilla files
    python pack_check.py mypack --mc 26.3                    # also say what a newer Minecraft refuses
    python pack_check.py mypack --json

Standard library only; Pillow, when installed, adds pixel checks. Exit code 1 means at least one error.
ERROR = the game drops the file or shows a missing texture. WARN = it loads, but probably not as intended.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import struct
import sys
import zipfile
from pathlib import Path, PurePosixPath

try:
    from PIL import Image
except ImportError:
    Image = None

FORMATS = {"resource": (75, 0), "data": (94, 1)}                 # version.json of 1.21.11
NEW_META = {"resource": 65, "data": 82}                          # first format that requires min_format/max_format
PATH_OK = re.compile(r"[a-z0-9/._-]+\Z")
NAMESPACE_OK = re.compile(r"[a-z0-9._-]+\Z")
OVERLAY_OK = re.compile(r"^[-_a-zA-Z0-9.]+$")  # the rule of the game itself (OverlayMetadataSection)
JUNK = re.compile(r"(^|/)(\.DS_Store|Thumbs\.db|desktop\.ini|__MACOSX|\.git)(/|$)|(\.(bak|psd|xcf|bbmodel|aseprite|tmp)|~)$", re.I)
TEXT_FILES = (".json", ".mcmeta")

RESOURCE_DIRS = {"atlases", "blockstates", "equipment", "font", "items", "lang", "models", "particles", "post_effect", "shaders", "sounds", "texts", "textures", "waypoint_style"}
RESOURCE_FIX = {"item": "items", "model": "models", "texture": "textures", "blockstate": "blockstates", "fonts": "font", "atlas": "atlases", "sound": "sounds", "langs": "lang", "equipments": "equipment"}
DATA_FIX = {"advancements": "advancement", "functions": "function", "item_modifiers": "item_modifier", "loot_tables": "loot_table", "predicates": "predicate", "recipes": "recipe", "structures": "structure",
            "enchantments": "enchantment", "painting_variants": "painting_variant", "jukebox_songs": "jukebox_song", "dialogs": "dialog", "damage_types": "damage_type"}
TAG_FIX = {"blocks": "block", "items": "item", "fluids": "fluid", "entity_types": "entity_type", "game_events": "game_event", "functions": "function"}
NODES = {"model", "composite", "condition", "select", "range_dispatch", "empty", "bundle/selected_item", "special"}
PROPERTIES = {
    "condition": {"broken", "bundle/has_selected_item", "carried", "component", "custom_model_data", "damaged", "extended_view", "fishing_rod/cast", "has_component", "keybind_down", "selected", "using_item", "view_entity"},
    "select": {"block_state", "charge_type", "component", "context_dimension", "context_entity_type", "custom_model_data", "display_context", "local_time", "main_hand", "trim_material"},
    "range_dispatch": {"bundle/fullness", "compass", "cooldown", "count", "crossbow/pull", "custom_model_data", "damage", "time", "use_cycle", "use_duration"},
}
# item components that can be compared partly; every other component only answers "is it there?"
PARTIAL = {"damage", "enchantments", "stored_enchantments", "potion_contents", "custom_data", "container", "bundle_contents", "firework_explosion", "fireworks", "writable_book_content",
           "written_book_content", "attribute_modifiers", "trim", "jukebox_playable"}


def split(name: str) -> tuple[str, str]:
    space, _, path = name.rpartition(":")
    return space or "minecraft", path


def walk(node):
    """Every dict inside a JSON value."""
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


class Files:
    """A folder or a zip, seen as {path: bytes}. Reads lazily and never extracts."""

    def __init__(self, source: Path):
        self.source, self.zip = source, None
        if source.is_dir():
            self.names = {p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()}
        else:
            self.zip = zipfile.ZipFile(source)
            self.names = {n for n in self.zip.namelist() if not n.endswith("/")}

    def read(self, name: str) -> bytes:
        return self.zip.read(name) if self.zip else (self.source / name).read_bytes()


class Checker:
    def __init__(self, source, other=None, vanilla=None, mc: str = ""):
        self.files, self.mc = Files(Path(source)), mc
        self.names = self.files.names
        self.other = Files(Path(other)) if other else None
        self.vanilla = Files(Path(vanilla)).names if vanilla else None
        self.found: list[dict] = []
        self.json: dict[str, object] = {}
        self.used: set[str] = set()
        self.unverified = 0
        self.kind = ""
        self.roots = [""]
        self.own: set[str] = set()                                     # files that core_shader_kit.py wrote, by its own list

    def add(self, level: str, code: str, path: str, message: str) -> None:
        entry = {"level": level, "code": code, "path": path, "message": message}
        if entry not in self.found:
            self.found.append(entry)

    # ---- entry point
    def run(self) -> dict:
        top = {n.split("/")[0] for n in self.names}
        if "pack.mcmeta" not in self.names:
            inner = [n for n in self.names if n.count("/") == 1 and n.endswith("/pack.mcmeta")]
            hint = f"it is one folder too deep ({inner[0]}): zip the contents, not the folder" if inner else "every pack needs it at the top level"
            self.add("ERROR", "mcmeta-missing", "pack.mcmeta", "not found; " + hint)
        self.kind = "data" if "data" in top and "assets" not in top else "resource"
        if {"data", "assets"} <= top:
            self.add("WARN", "mixed-pack", "", "assets/ and data/ share one pack.mcmeta, but the two format numbers differ; ship two packs")
        self.parse()
        kit = self.json.get("assets/mck/core-shader-kit.json")
        self.own = set(kit.get("files", [])) if isinstance(kit, dict) else set()
        self.meta()
        self.paths()
        for root in self.roots:
            self.resources(root)
            self.datapack(root)
        self.unused()
        self.cross()
        self.fonts_and_shaders()
        levels = [f["level"] for f in self.found]
        return {"pack": str(self.files.source), "kind": self.kind, "files": len(self.names), "errors": levels.count("ERROR"), "warnings": levels.count("WARN"), "unverified_vanilla_references": self.unverified, "findings": self.found}

    def parse(self) -> None:
        def pairs(items):
            keys = [k for k, _ in items]
            double = {k for k in keys if keys.count(k) > 1}
            if double:
                raise ValueError(f"key {sorted(double)[0]!r} appears twice; only the last one would count")
            return dict(items)
        for name in sorted(self.names):
            if name.endswith(TEXT_FILES):
                try:
                    self.json[name] = json.loads(self.files.read(name).decode("utf-8"), object_pairs_hook=pairs)
                except (ValueError, UnicodeDecodeError) as problem:
                    self.add("ERROR", "json", name, str(problem))

    # ---- pack.mcmeta
    def formats(self, block: dict, path: str, overlay: bool = False) -> None:
        def number(value, top):
            if isinstance(value, int) and not isinstance(value, bool):
                return value, (10 ** 9 if top else 0)
            if isinstance(value, list) and 1 <= len(value) <= 2 and all(isinstance(v, int) for v in value):
                return value[0], (value[1] if len(value) == 2 else (10 ** 9 if top else 0))
            return None
        new, target = NEW_META[self.kind], FORMATS[self.kind]
        low, high = number(block.get("min_format"), False), number(block.get("max_format"), True)
        old = block.get("formats" if overlay else "supported_formats", None if overlay else block.get("pack_format"))
        if low is None or high is None:
            self.add("ERROR", "mcmeta-format", path, f"{self.kind} format {new} and later needs both min_format and max_format (a number or [major, minor]); 1.21.11 is {list(target)}")
            return
        if low > high:
            self.add("ERROR", "mcmeta-format", path, f"min_format {low[0]} is greater than max_format {high[0]}")
        if not overlay and not low <= target <= high:
            self.add("ERROR", "mcmeta-target", path, f"range does not include 1.21.11 ({self.kind} format {target[0]}.{target[1]}); players see an incompatible-pack warning")
        legacy = "formats" if overlay else "supported_formats"
        if low[0] < new and legacy not in block:
            self.add("ERROR", "mcmeta-legacy", path, f"the range reaches below {new}, so older games also need {legacy}" + ("" if overlay else " and pack_format"))
        if low[0] >= new and old is not None and legacy in block:
            self.add("ERROR", "mcmeta-legacy", path, f"{legacy} is not allowed when min_format is {new} or later; remove it")

    def meta(self) -> None:
        data = self.json.get("pack.mcmeta")
        if not isinstance(data, dict):
            return
        pack = data.get("pack")
        if not isinstance(pack, dict):
            self.add("ERROR", "mcmeta", "pack.mcmeta", "needs a \"pack\" object")
            return
        if "description" not in pack:
            self.add("ERROR", "mcmeta", "pack.mcmeta", "description is required")
        self.formats(pack, "pack.mcmeta")
        for entry in (data.get("overlays") or {}).get("entries", []):
            folder = entry.get("directory", "")
            where = f"pack.mcmeta overlay {folder!r}"
            if not OVERLAY_OK.match(folder):
                self.add("ERROR", "overlay-name", where, "only letters, digits, _ - and . are allowed, and no slashes")
            elif not any(n.startswith(folder + "/") for n in self.names):
                self.add("ERROR", "overlay-missing", where, "the folder does not exist")
            else:
                self.roots.append(folder + "/")
            self.formats(entry, where, overlay=True)

    # ---- names and folders
    def paths(self) -> None:
        lower: dict[str, str] = {}
        for name in sorted(self.names):
            if name.startswith("/") or "\\" in name or ".." in PurePosixPath(name).parts:
                self.add("ERROR", "unsafe-path", name, "absolute, backslash or parent path in a zip")
            if lower.setdefault(name.lower(), name) != name:
                self.add("ERROR", "case-clash", name, f"differs only by case from {lower[name.lower()]}")
            if JUNK.search(name):
                self.add("WARN", "junk", name, "editor or system file; leave it out of the release")
                continue
            root = next((r for r in self.roots if r and name.startswith(r)), "")
            parts = name[len(root):].split("/")
            if parts[0] not in ("assets", "data"):
                continue
            if len(parts) > 2 and not NAMESPACE_OK.match(parts[1]):
                self.add("ERROR", "namespace", name, "a namespace may only use a-z 0-9 _ - .")
            elif not PATH_OK.match("/".join(parts)):
                self.add("ERROR", "path-case", name, "resource names are lower case: a-z 0-9 / . _ -")
            if len(parts) < 4:
                continue
            kind = parts[2]
            if parts[0] == "assets":
                if kind not in RESOURCE_DIRS:
                    self.add("ERROR" if kind in RESOURCE_FIX else "WARN", "folder", name, f"the game never reads assets/<namespace>/{kind}/" + (f"; use {RESOURCE_FIX[kind]}/" if kind in RESOURCE_FIX else ""))
                elif kind == "textures" and parts[3] in ("items", "blocks"):
                    self.add("WARN", "folder", name, f"textures/{parts[3]}/ is not stitched since 1.13; use textures/{parts[3][:-1]}/")
            elif kind in DATA_FIX:
                self.add("ERROR", "folder", name, f"data folders are singular since 1.21: {DATA_FIX[kind]}/")
            elif kind == "tags" and parts[3] in TAG_FIX:
                self.add("ERROR", "folder", name, f"data folders are singular since 1.21: tags/{TAG_FIX[parts[3]]}/")

    # ---- references
    def exists(self, side: str, folder: str, ref: str, ending: str) -> bool | None:
        """True or False for our files; None when a vanilla file cannot be checked."""
        space, path = split(ref)
        for root in self.roots:
            name = f"{root}{side}/{space}/{folder}/{path}{ending}"
            if name in self.names:
                self.used.add(name)
                return True
        if space == "minecraft":
            if self.vanilla is None:
                self.unverified += 1
                return None
            return f"{side}/minecraft/{folder}/{path}{ending}" in self.vanilla
        return False

    def need(self, side, folder, ref, ending, where, what) -> bool:
        if not isinstance(ref, str):
            self.add("ERROR", "reference", where, f"{what} must be a name, got {ref!r}")
            return False
        if not PATH_OK.match(split(ref)[1]) or not NAMESPACE_OK.match(split(ref)[0]):
            self.add("ERROR", "reference", where, f"{what} {ref!r} is not a valid resource name")
            return False
        ok = self.exists(side, folder, ref, ending)
        if ok is False:
            self.add("ERROR", f"missing-{what.replace(' ', '-')}", where, f"{what} {ref} not found ({side}/{split(ref)[0]}/{folder}/{split(ref)[1]}{ending})")
        return ok is not False

    def tree(self, root: str, side: str, folder: str, ending: str = ".json"):
        for name in sorted(self.names):
            if name.startswith(root + side + "/") and name.endswith(ending):
                parts = name[len(root):].split("/")
                if len(parts) > 3 and parts[2] == folder:
                    yield name, parts[1], "/".join(parts[3:])[:-len(ending)]

    # ---- resource pack
    def resources(self, root: str) -> None:
        for name, _, _ in self.tree(root, "assets", "items"):
            data = self.json.get(name)
            if isinstance(data, dict):
                if "model" not in data:
                    self.add("ERROR", "item-definition", name, "needs a \"model\" object at the top")
                else:
                    self.node(data["model"], name)
        for name, space, path in self.tree(root, "assets", "models"):
            if isinstance(self.json.get(name), dict):
                self.model(name, f"{space}:{path}")
        for name, _, _ in self.tree(root, "assets", "blockstates"):
            for node in walk(self.json.get(name)):
                if isinstance(node.get("model"), str):
                    self.need("assets", "models", node["model"], ".json", name, "model")
        for name, _, _ in self.tree(root, "assets", "equipment"):
            for layer, entries in ((self.json.get(name) or {}).get("layers") or {}).items():
                for entry in entries:
                    self.need("assets", f"textures/entity/equipment/{layer}", entry.get("texture"), ".png", name, "texture")
        for name, _, _ in self.tree(root, "assets", "font"):
            for provider in (self.json.get(name) or {}).get("providers", []):
                self.font(name, provider)
        for name, _, _ in self.tree(root, "assets", "lang"):
            for key, value in (self.json.get(name) or {}).items():
                if not isinstance(value, str):
                    self.add("ERROR", "lang", name, f"{key} must be a string")
        for name, _, path in self.tree(root, "assets", "atlases"):
            for source in (self.json.get(name) or {}).get("sources", []):
                if split(source.get("type", ""))[1] == "single":
                    self.need("assets", "textures", source.get("resource"), ".png", name, "texture")
        for name in [n for n in self.names if n.startswith(root + "assets/") and n.endswith("/sounds.json")]:
            space = name[len(root):].split("/")[1]
            for event in (self.json.get(name) or {}).values():
                for sound in event.get("sounds", []) if isinstance(event, dict) else []:
                    entry = sound if isinstance(sound, dict) else {"name": sound}
                    if entry.get("type", "file") == "file":
                        self.need("assets", "sounds", entry.get("name") if ":" in str(entry.get("name")) else f"{space}:{entry.get('name')}" if space == "minecraft" else entry.get("name"), ".ogg", name, "sound")
        for name, _, path in self.tree(root, "assets", "textures", ".png"):
            self.texture(name, path)

    def node(self, node, where: str) -> None:
        if not isinstance(node, dict):
            self.add("ERROR", "item-definition", where, "a model node must be an object with a type")
            return
        kind = split(str(node.get("type")))[1]
        if kind not in NODES:
            self.add("ERROR", "item-definition", where, f"unknown model type {node.get('type')!r}")
            return
        if kind == "model":
            self.need("assets", "models", node.get("model"), ".json", where, "model")
        elif kind == "special":
            self.need("assets", "models", node.get("base"), ".json", where, "model")
        elif kind == "composite":
            for child in node.get("models", []):
                self.node(child, where)
        elif kind in PROPERTIES:
            prop = split(str(node.get("property")))[1]
            if prop not in PROPERTIES[kind]:
                self.add("ERROR", "item-definition", where, f"{kind} has no property {node.get('property')!r}")
            if kind == "condition":
                for branch in ("on_true", "on_false"):
                    self.node(node.get(branch), where)
                return
            entries = node.get("cases" if kind == "select" else "entries", [])
            if not entries:
                self.add("ERROR", "item-definition", where, f"{kind} without {'cases' if kind == 'select' else 'entries'}")
            for entry in entries:
                self.node(entry.get("model"), where)
            seen = [json.dumps(w, sort_keys=True) for e in entries if kind == "select" for w in (e.get("when") if isinstance(e.get("when"), list) else [e.get("when")])]
            if len(seen) != len(set(seen)):
                self.add("ERROR", "item-definition", where, "two cases share the same \"when\" value")
            if "fallback" in node:
                self.node(node["fallback"], where)
            else:
                self.add("WARN", "no-fallback", where, f"{kind} without fallback shows the missing model when nothing matches")

    def find_model(self, ref: str):
        space, path = split(ref)
        return next((self.json.get(f"{r}assets/{space}/models/{path}.json") for r in self.roots if f"{r}assets/{space}/models/{path}.json" in self.names), None)

    def model(self, name: str, ref: str) -> None:
        data, textures, chain, parent = self.json[name], {}, [], ref
        complete = True
        while parent:
            if parent in chain:
                self.add("ERROR", "parent-loop", name, " -> ".join([*chain, parent]))
                return
            chain.append(parent)
            entry = self.find_model(parent)
            if not isinstance(entry, dict):
                complete = parent.endswith(("builtin/generated", "item/generated", "item/handheld")) and split(parent)[0] == "minecraft"
                break
            textures = {**entry.get("textures", {}), **textures}
            nxt = entry.get("parent")
            if nxt and split(nxt)[1] != "builtin/generated" and not self.need("assets", "models", nxt, ".json", name, "parent"):
                return
            parent = nxt and ":".join(split(nxt))
        if data.get("overrides"):
            self.add("ERROR", "legacy-overrides", name, "\"overrides\" is ignored since 1.21.4; move the choice into assets/<namespace>/items/")
        for key, value in data.get("textures", {}).items():
            path = value.get("sprite") if isinstance(value, dict) else value
            if isinstance(path, str) and not path.startswith("#"):
                if self.need("assets", "textures", path, ".png", name, "texture") and not self.stitched(path):
                    self.add("ERROR", "atlas", name, f"texture {path} is outside item/ and block/, so no atlas contains it; move it or add an atlases/ source")
        sheets = {self.stitched(v) for v in textures.values() if isinstance(v, str) and not v.startswith("#") and self.stitched(v)}
        if len(sheets) > 1:
            self.add("ERROR", "atlas-mix", name, "one model cannot mix item/ and block/ textures: since 1.21.11 they are two atlases")
        elif sheets == {"items"} and "/models/block/" in name:
            self.add("ERROR", "atlas-mix", name, "a block model can only use the blocks atlas, not item/ textures")
        for i, element in enumerate(data.get("elements", [])):
            self.element(name, i, element, textures, complete)

    def stitched(self, ref: str) -> str | None:
        space, path = split(ref)
        for atlas, folder in (("items", "item/"), ("blocks", "block/")):
            if path.startswith(folder):
                return atlas
            for root in self.roots:
                for source in (self.json.get(f"{root}assets/minecraft/atlases/{atlas}.json") or {}).get("sources", []):
                    kind = split(source.get("type", ""))[1]
                    if kind == "single" and ":".join(split(source.get("resource", ""))) == f"{space}:{path}" or kind == "directory" and path.startswith(source.get("prefix", "\0")) or kind == "paletted_permutations":
                        return atlas
        return None

    def element(self, name, i, element, textures, complete) -> None:
        where = f"elements[{i}]"
        corners = [*element.get("from", []), *element.get("to", [])]
        if len(corners) != 6 or not all(isinstance(v, (int, float)) for v in corners):
            self.add("ERROR", "element", name, f"{where} needs from and to with three numbers each")
            return
        if min(corners) < -16 or max(corners) > 32:
            self.add("ERROR", "element-bounds", name, f"{where} leaves the -16..32 box; the game rejects the whole model")
        if any(corners[k] > corners[k + 3] for k in range(3)):
            self.add("WARN", "element", name, f"{where} has from greater than to; faces turn inside out")
        turn = element.get("rotation")
        if turn is not None and not ("origin" in turn and ({"axis", "angle"} <= turn.keys() or {"x", "y", "z"} & turn.keys())):
            self.add("ERROR", "element", name, f"{where} rotation needs origin and either axis + angle or x, y, z")
        if not element.get("faces"):
            self.add("ERROR", "element", name, f"{where} has no faces; the game expects 1 to 6")
        for side, face in (element.get("faces") or {}).items():
            slot = str(face.get("texture", ""))
            if complete and slot.startswith("#") and slot[1:] not in textures:
                self.add("ERROR", "texture-slot", name, f"{where}.{side} uses {slot}, which no model in the parent chain defines")
            if any(not 0 <= v <= 16 for v in face.get("uv", [])):
                self.add("WARN", "uv", name, f"{where}.{side} uv leaves 0..16 and samples a neighbour in the atlas")

    def font(self, name: str, provider: dict) -> None:
        kind = split(str(provider.get("type")))[1]
        if kind == "reference":
            self.need("assets", "font", provider.get("id"), ".json", name, "font")
        elif kind == "bitmap":
            ref = str(provider.get("file"))
            if not ref.endswith(".png"):
                self.add("ERROR", "font", name, f"bitmap file {ref!r} must include .png")
                return
            if not self.need("assets", "textures", ref[:-4], ".png", name, "texture"):
                return
            rows, height = provider.get("chars", []), provider.get("height", 8)
            if not rows or len({len(r) for r in rows}) > 1:
                self.add("ERROR", "font", name, f"{ref}: every chars row needs the same number of characters")
                return
            letters = [c for row in rows for c in row if c not in "\0 "]
            double = sorted({c for c in letters if letters.count(c) > 1})
            if double:
                self.add("WARN", "font", name, f"{ref}: U+{ord(double[0]):04X} is listed {letters.count(double[0])} times; the game logs it and draws only one of them")
            if provider.get("ascent", 0) > height:
                self.add("ERROR", "font", name, f"{ref}: ascent {provider['ascent']} is higher than height {height}")
            space, path = split(ref)
            size = next((self.size(f"{r}assets/{space}/textures/{path}") for r in self.roots if f"{r}assets/{space}/textures/{path}" in self.names), None)
            if size:
                if size[0] % len(rows[0]) or size[1] % len(rows):
                    self.add("ERROR", "font", name, f"{ref}: {size[0]}x{size[1]} does not divide into {len(rows[0])}x{len(rows)} glyphs")
                elif size[0] // len(rows[0]) > 256 or size[1] // len(rows) > 256:
                    self.add("ERROR", "font", name, f"{ref}: one glyph may be at most 256x256 pixels")

    def size(self, name: str) -> tuple[int, int] | None:
        head = self.files.read(name)[:24]
        return struct.unpack(">II", head[16:24]) if head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) == 24 else None

    def texture(self, name: str, path: str) -> None:
        size = self.size(name)
        if size is None:
            self.add("ERROR", "png", name, "not a PNG file (renamed JPG or WebP?)")
            return
        w, h = size
        meta = self.json.get(name + ".mcmeta") or {}
        self.used.add(name + ".mcmeta")
        if path.startswith(("item/", "block/")):
            if "animation" in meta:
                frame = meta["animation"].get("width", min(w, h)), meta["animation"].get("height", min(w, h))
                if w % frame[0] or h % frame[1]:
                    self.add("ERROR", "texture-size", name, f"{w}x{h} is not a whole number of {frame[0]}x{frame[1]} frames")
            elif h > w and h % w == 0 and path.startswith("block/"):
                self.add("WARN", "texture-size", name, f"{w}x{h} looks like an animation strip, but there is no .mcmeta")
            if min(w, h) % 16 and path.startswith("block/"):
                self.add("WARN", "texture-size", name, f"{w}x{h}: sides that are not a multiple of 16 lower the mipmap level of the whole blocks atlas")
            if max(w, h) > 1024:
                self.add("WARN", "texture-size", name, f"{w}x{h} costs a lot of atlas space and video memory")
        data_sheet = name in self.own and "/wardrobe_" in name           # read by the shader pixel by pixel, never stretched over the armour
        if "/equipment/" in name and "/humanoid" in name and w != 2 * h and not data_sheet:
            self.add("ERROR", "texture-size", name, f"{w}x{h}: humanoid armour sheets are 2:1 (64x32)")
        scaling = (meta.get("gui") or {}).get("scaling") or {}
        if scaling.get("type") == "nine_slice":
            border = scaling.get("border", 0)
            b = border if isinstance(border, dict) else dict.fromkeys(("left", "right", "top", "bottom"), border)
            if b["left"] + b["right"] >= scaling.get("width", 0) or b["top"] + b["bottom"] >= scaling.get("height", 0):
                self.add("ERROR", "nine-slice", name, "the borders leave no centre to stretch")
            beat = meta.get("animation") or {}                            # a moving sprite: scaling counts for one frame
            if (scaling.get("width"), scaling.get("height")) != (beat.get("width", w), beat.get("height", h)):
                self.add("WARN", "nine-slice", name, f"scaling says {scaling.get('width')}x{scaling.get('height')}, the image is {w}x{h}")
        if Image is not None:
            try:
                with Image.open(io.BytesIO(self.files.read(name))) as picture:
                    if picture.convert("RGBA").getchannel("A").getextrema()[1] == 0 and not path.startswith("gui/sprites/"):      # an empty sprite is how vanilla bars are hidden
                        self.add("WARN", "texture-empty", name, "every pixel is transparent")
            except OSError as problem:
                self.add("ERROR", "png", name, str(problem))

    # ---- data pack
    def datapack(self, root: str) -> None:
        for name in sorted(n for n in self.json if n.startswith(root + "data/")):
            for node in walk(self.json[name]):
                for key, value in node.get("predicates", {}).items() if isinstance(node.get("predicates"), dict) else ():
                    if split(key)[1] not in PARTIAL and value != {}:
                        self.add("ERROR", "item-predicate", name, f"{key} cannot be compared under \"predicates\"; use \"components\" for an exact match")
        for name, space, path in self.tree(root, "data", "advancement"):
            data = self.json.get(name)
            if not isinstance(data, dict):
                continue
            if data.get("parent"):
                self.need("data", "advancement", data["parent"], ".json", name, "parent advancement")
            rewards = data.get("rewards") or {}
            for key, folder, ending in (("function", "function", ".mcfunction"), ("loot", "loot_table", ".json"), ("recipes", "recipe", ".json")):
                for ref in rewards.get(key, []) if isinstance(rewards.get(key), list) else [rewards[key]] if key in rewards else []:
                    self.need("data", folder, ref, ending, name, key)
            known = set(data.get("criteria") or {})
            if not known:
                self.add("ERROR", "advancement", name, "needs at least one criterion")
            for wanted in {c for group in data.get("requirements", []) for c in group} - known:
                self.add("ERROR", "advancement", name, f"requirement {wanted!r} is not a criterion")
        for name, _, _ in self.tree(root, "data", "recipe"):
            data = self.json.get(name)
            if isinstance(data, dict) and "pattern" in data:
                used, keys = set("".join(data["pattern"])) - {" "}, set(data.get("key", {}))
                if used != keys:
                    self.add("ERROR", "recipe", name, f"pattern and key disagree about {sorted(used ^ keys)}")
                if len({len(r) for r in data["pattern"]}) > 1 or len(data["pattern"]) > 3:
                    self.add("ERROR", "recipe", name, "pattern rows must have equal length, three rows at most")
            if isinstance(data, dict) and isinstance(data.get("result"), dict) and "id" not in data["result"]:
                self.add("ERROR", "recipe", name, "result uses \"id\" since 1.20.5, not \"item\"")
        for name, _, path in self.tree(root, "data", "tags"):
            for value in (self.json.get(name) or {}).get("values", []):
                ref, required = (value.get("id", ""), value.get("required", True)) if isinstance(value, dict) else (value, True)
                if path.startswith("function/") and required and not ref.startswith("#"):
                    self.need("data", "function", ref, ".mcfunction", name, "function")
        for name, _, _ in self.tree(root, "data", "function", ".mcfunction"):
            macro = False
            for number, line in enumerate(self.files.read(name).decode("utf-8", "replace").splitlines(), 1):
                line = line.strip()
                macro = line.startswith("$")
                if line.startswith("/"):
                    self.add("ERROR", "function", f"{name}:{number}", "commands in a function have no leading slash")
                if macro and "$(" not in line:
                    self.add("ERROR", "function", f"{name}:{number}", "a $ line needs at least one $(variable)")
                if line.startswith("#"):
                    continue
                for ref in re.findall(r"[\[,|]((?:minecraft:)?[a-z_/]+)~[\[{\"]", line):
                    if split(ref)[1] not in PARTIAL:
                        self.add("WARN", "item-predicate", f"{name}:{number}", f"{ref}~ only asks whether the component exists; use {ref}= to compare it")
                if macro:
                    continue
                for ref in re.findall(r"(?:^|run |schedule )function ([a-z0-9_.-]+:[a-z0-9_./-]+)", line):
                    self.need("data", "function", ref, ".mcfunction", f"{name}:{number}", "function")
                for ref in re.findall(r"\bloot ([a-z0-9_.-]+:[a-z0-9_./-]+)", line):
                    self.need("data", "loot_table", ref, ".json", f"{name}:{number}", "loot table")

    # ---- whole pack
    def unused(self) -> None:
        skins = {split(ref) for n in (self.other.names if self.other else ()) if n.endswith(".mcfunction")
                 for ref in re.findall(rb'\btexture:"([a-z0-9_.-]+:entity/[a-z0-9_./-]+)"', self.other.read(n)) for ref in [ref.decode()]}
        self.used |= {f"assets/{space}/textures/{path}.png" for space, path in skins}      # mannequins wear a skin that only the data pack names
        self.used |= {n for n in self.own if n.endswith("/wardrobe_bare.png")}
        for name in sorted(self.names):
            root = next((r for r in self.roots if r and name.startswith(r)), "")
            parts = name[len(root):].split("/")
            if parts[0] != "assets" or len(parts) < 4 or parts[1] == "minecraft" or name in self.used:
                continue
            if parts[2] == "models" or parts[2] == "sounds" or parts[2] == "textures" and parts[3] in ("item", "block", "font", "entity") and name.endswith(".png"):
                self.add("WARN", "unused", name, "nothing in this pack refers to it")
            elif name.endswith(".png.mcmeta") and name[:-7] not in self.names:
                self.add("ERROR", "unused", name, "metadata without its texture")

    def cross(self) -> None:
        """Names a data pack gives to the resource pack, checked when both halves are known."""
        if self.other is None:
            return
        res, dat = (self.files, self.other) if self.kind == "resource" else (self.other, self.files)
        targets = {"item_model": "items/{}.json", "tooltip_style": "textures/gui/sprites/tooltip/{}_background.png"}
        for name in sorted(n for n in dat.names if n.endswith((".json", ".mcfunction"))):
            text = dat.read(name).decode("utf-8", "replace")
            for key, pattern in targets.items():
                for ref in set(re.findall(r'"?(?:minecraft:)?%s"?\s*[:=]\s*"([a-z0-9_.-]+:[a-z0-9_./-]+)"' % key, text)):
                    self.other_side(res, name, key, ref, pattern)
            if "/trim_material/" in name:
                continue
            if "/trim_pattern/" in name:
                self.trim(res, dat, name, text)
                continue
            for ref in set(re.findall(r'"asset_id"\s*:\s*"([a-z0-9_.-]+:[a-z0-9_./-]+)"', text)):
                self.other_side(res, name, "asset_id", ref, "textures/painting/{}.png" if "/painting_variant/" in name else "equipment/{}.json")

    def trim(self, res, dat, name: str, text: str) -> None:
        """A worn trim is the sprite trims/entity/<layer>/<pattern>_<material asset_name>; the armor_trims atlas has to list it."""
        try:
            space, path = split(json.loads(text)["asset_id"])
            materials = {json.loads(dat.read(n).decode("utf-8")).get("asset_name", "") for n in dat.names if "/trim_material/" in n and n.endswith(".json")}
            sources = [s for n in res.names if n.endswith("assets/minecraft/atlases/armor_trims.json") for s in json.loads(res.read(n).decode("utf-8")).get("sources", [])]
        except (KeyError, ValueError):
            self.add("ERROR", "json", name, "trim pattern needs an asset_id, and its materials and atlas must be valid JSON")
            return
        if space == "minecraft":
            return
        listed = {":".join(split(s.get("resource", ""))) for s in sources if split(s.get("type", ""))[1] == "single"}
        generated = {":".join(split(t)) for s in sources if split(s.get("type", ""))[1] == "paletted_permutations" for t in s.get("textures", [])}
        folders = [s.get("prefix", "") for s in sources if split(s.get("type", ""))[1] == "directory"]
        winged = any("/equipment/" in n and n.endswith(".json") and b'"wings"' in res.read(n) for n in res.names)
        for layer in ("humanoid", "humanoid_leggings", *(["wings"] if winged else [])):
            base = f"trims/entity/{layer}/{path}"
            ok = f"{space}:{base}" in generated or any(f"{space}:{base}_{m}" in listed for m in materials) or any(base.startswith(f) for f in folders)
            if not ok:
                self.add("ERROR", "cross", name, f"no sprite {space}:{base}_<material> in assets/minecraft/atlases/armor_trims.json; the worn trim shows the missing texture")

    def fonts_and_shaders(self) -> None:
        """Two things a look at the pack does not show: font files, and shaders that a newer game refuses together with the whole pack."""
        for name in sorted(n for n in self.names if n.lower().endswith((".ttf", ".otf", ".ttc"))):
            self.add("WARN", "font-file", name, "a font file. In November 2026 a prepared one could run a program on a player's computer; Mojang repaired 26.1 to 26.4.1, not 1.21.11. Take it only from somebody you trust, or use pictures of letters")
        if self.mc and tuple(int(n) for n in re.findall(r"\d+", self.mc)[:2]) >= (26, 3):
            old = [n for n in sorted(self.names) if "/shaders/" in n and n.endswith((".vsh", ".fsh", ".glsl")) and b"#moj_import" in self.files.read(n)]
            if old:
                self.add("ERROR", "old-shader", old[0], f"{len(old)} shader files were written for Minecraft before 26.3. The game of {self.mc} cannot read them and then switches off ALL resource packs of the player")

    def other_side(self, files: Files, where: str, key: str, ref: str, pattern: str) -> None:
        space, path = split(ref)
        if space != "minecraft" and f"assets/{space}/{pattern.format(path)}" not in files.names:
            self.add("ERROR", "cross", where, f"{key} {ref} has no assets/{space}/{pattern.format(path)} in the resource pack")


def check(source, other=None, vanilla=None, mc: str = "") -> dict:
    return Checker(source, other, vanilla, mc).run()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pack")
    parser.add_argument("--with", dest="other", help="the matching data pack or resource pack")
    parser.add_argument("--vanilla", help="client.jar of the target version, or a folder with its assets/ and data/")
    parser.add_argument("--mc", default="", help="the Minecraft version of the players, for example 26.3")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = check(args.pack, args.other, args.vanilla, args.mc)
    except (OSError, zipfile.BadZipFile) as problem:
        print(f"cannot read {args.pack}: {problem}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for f in sorted(report["findings"], key=lambda f: (f["level"], f["path"])):
            print(f"{f['level']:5} {f['code']:16} {f['path']}: {f['message']}")
        note = f", {report['unverified_vanilla_references']} vanilla references not checked (use --vanilla client.jar)" if report["unverified_vanilla_references"] else ""
        print(f"{report['kind']} pack, {report['files']} files: {report['errors']} errors, {report['warnings']} warnings{note}")
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

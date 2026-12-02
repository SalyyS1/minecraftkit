"""Generate Nexo and CraftEngine native configs from a vanilla resource pack + item spec.

Input: a vanilla resource pack folder (``assets/<namespace>/textures|models/...``)
and a small JSON item spec. Output: a mapping of server-relative POSIX paths to
file bytes, ready for :mod:`custom_content_deployer` to diff, back up and write.

Every config key emitted here is taken from the plugins' own documentation
(retrieved 2026-12-03). Sources, per key family:

Nexo (https://docs.nexomc.com):
  - items/<store>/<file>.yml and pack/external_packs/<store>/assets/...  -> community-guides/vendors
  - itemname, material (defaults PAPER), lore                             -> configuration/items
  - Pack.model, Pack.texture, namespace:path references                    -> general-usage/faq
  - Pack.parent_model "block/cube_all" + texture, Mechanics.custom_block
    {type: NOTEBLOCK, model: <item id>}                                    -> mechanics/custom-block-mechanics/noteblock-mechanic
  - Mechanics.furniture.hitbox.barriers ["0,0,0"]                         -> mechanics/furniture-mechanic
  - /nexo reload                                                           -> general-usage/commands

CraftEngine (https://github.com/Xiao-MoMi/craft-engine-wiki, docs/):
  - resources/<pack>/{pack.yml, configuration/, resourcepack/assets/}      -> getting_start/project_structure
  - pack.yml author/version/description/namespace                          -> craft-engine common-files default_assets/pack.yml
  - items.<ns:id>.material, data.item_name, data.lore, texture, model      -> getting_start/items, getting_start/item_models
  - behavior block_item + block.state.{auto_state: note_block, texture|model},
    block.settings.hardness, block.loot.template default:loot_table/self   -> getting_start/first_block
  - behavior furniture_item, rules.ground, furniture.variants.ground.elements/hitboxes,
    furniture.loot template default:loot_table/furniture                   -> getting_start/first_furniture
  - element {type: model_engine, model: <name>}                            -> configuration/furniture/variants
  - /ce reload all                                                         -> reference/commands

ItemsAdder (https://wiki.itemsadder.com):
  - contents/<namespace>/configs/*.yml + contents/<namespace>/resourcepack/assets/...
    ("folders structure method 2"), info.namespace, items:                -> plugin-usage/beginners/configs-and-resourcepack
  - name (4.0.9+), lore                                                    -> adding-content/items/item-properties/basic
  - material (optional), graphics.texture / graphics.model (4.0.13+, MC 1.21.4+) -> adding-content/items/modern-items-creation
  - behaviours.block.placed_model.type REAL_NOTE, behaviours.block.hardness -> adding-content/blocks
  - behaviours.furniture.solid                                             -> adding-content/furnitures/example
  - /iazip (runs /iareload and generates the pack)                         -> plugin-usage/plugin-configuration/commands
"""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any

SUPPORTED_PLATFORMS = ("nexo", "craftengine", "itemsadder")
SUPPORTED_KINDS = ("item", "block", "furniture")
# Namespace/path rules documented by CraftEngine (and vanilla ResourceLocation).
_NAMESPACE_RE = re.compile(r"^[a-z0-9_][a-z0-9_.\-]*$")
_PATH_RE = re.compile(r"^[a-z0-9_.\-/]+$")
_ID_RE = re.compile(r"^[a-z0-9_\-]+$")
_PACK_NAME_RE = re.compile(r"^[A-Za-z0-9_\-]+$")
_MATERIAL_RE = re.compile(r"^[A-Za-z0-9_]+$")
MAX_ITEMS = 500
MAX_PACK_FILES = 20_000
MAX_PACK_BYTES = 512 * 1024 * 1024

NEXO_ROOT = "plugins/Nexo"
CRAFTENGINE_ROOT = "plugins/CraftEngine"
ITEMSADDER_ROOT = "plugins/ItemsAdder"
RELOAD_COMMANDS = {
    # RCON commands are sent without the leading slash.
    "nexo": "nexo reload",
    "craftengine": "ce reload all",
    "itemsadder": "iazip",
}


class SpecError(ValueError):
    """Raised when the item spec or source pack is invalid."""


# --------------------------------------------------------------------------- YAML


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise SpecError("Non-finite numbers cannot be written to plugin YAML.")
        return json.dumps(value)
    return _yaml_quote(str(value))


# Code points YAML 1.1 parsers treat as line breaks or reject; json.dumps leaves them raw.
_YAML_UNSAFE_CHARS = re.compile("[\x7f-\x9f\u2028\u2029\ufffe\uffff\ud800-\udfff]")
# Plain keys SnakeYAML (YAML 1.1) would resolve to booleans or null.
_YAML_RESERVED_KEYS = frozenset({"y", "n", "yes", "no", "on", "off", "true", "false", "null", "~"})


def _yaml_quote(text: str) -> str:
    """Double-quoted YAML scalar: JSON escaping plus \\uXXXX escapes for YAML-hostile code points."""
    quoted = json.dumps(text, ensure_ascii=False)
    return _YAML_UNSAFE_CHARS.sub(lambda match: "\\u%04x" % ord(match.group()), quoted)


def _yaml_key(key: str) -> str:
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_\-]*", key) and key.lower() not in _YAML_RESERVED_KEYS:
        return key
    return _yaml_quote(key)


def dump_yaml(data: Any, indent: int = 0) -> str:
    """Minimal deterministic YAML emitter for dict/list/scalar trees (zero dependency)."""
    pad = "  " * indent
    lines: list[str] = []
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, (dict, list)) and value:
                lines.append(f"{pad}{_yaml_key(str(key))}:")
                lines.append(dump_yaml(value, indent + 1).rstrip("\n"))
            elif isinstance(value, dict):
                lines.append(f"{pad}{_yaml_key(str(key))}: {{}}")
            elif isinstance(value, list):
                lines.append(f"{pad}{_yaml_key(str(key))}: []")
            else:
                lines.append(f"{pad}{_yaml_key(str(key))}: {_yaml_scalar(value)}")
    elif isinstance(data, list):
        for value in data:
            if isinstance(value, (dict, list)) and value:
                inner = dump_yaml(value, indent + 1).rstrip("\n").split("\n")
                lines.append(f"{pad}- {inner[0].lstrip()}")
                lines.extend(inner[1:])
            elif isinstance(value, dict):
                lines.append(f"{pad}- {{}}")
            elif isinstance(value, list):
                lines.append(f"{pad}- []")
            else:
                lines.append(f"{pad}- {_yaml_scalar(value)}")
    else:
        lines.append(f"{pad}{_yaml_scalar(data)}")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- spec


def _resource_ref(raw: Any, field: str, default_ns: str) -> tuple[str, str]:
    if not isinstance(raw, str) or not raw.strip():
        raise SpecError(f"'{field}' must be a non-empty 'namespace:path' string.")
    text = raw.strip()
    namespace, _, path = text.rpartition(":")
    namespace = namespace or default_ns
    if path.endswith((".png", ".json")):
        raise SpecError(f"'{field}' must not include a file extension: {raw!r}")
    if not _NAMESPACE_RE.match(namespace) or not _PATH_RE.match(path) or ".." in path.split("/"):
        raise SpecError(f"'{field}' {raw!r} violates namespace/path rules (lowercase a-z0-9_.-/ only).")
    return namespace, path


def _is_finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _vec(raw: Any, field: str) -> str:
    if not isinstance(raw, list) or len(raw) != 3 or not all(_is_finite_number(v) for v in raw):
        raise SpecError(f"'{field}' must be a list of 3 numbers.")
    return ",".join(f"{v:g}" for v in raw)


def normalize_spec(spec: Any) -> dict[str, Any]:
    """Validate the user-supplied spec and return a normalized copy."""
    if not isinstance(spec, dict):
        raise SpecError("Spec must be a JSON object with 'pack' and 'items'.")
    pack = spec.get("pack")
    if not isinstance(pack, dict):
        raise SpecError("'pack' must be an object with at least 'name' and 'namespace'.")
    name = pack.get("name")
    namespace = pack.get("namespace")
    if not isinstance(name, str) or not _PACK_NAME_RE.match(name):
        raise SpecError("'pack.name' must match [A-Za-z0-9_-]+ (used as a folder name).")
    if not isinstance(namespace, str) or not _NAMESPACE_RE.match(namespace) or namespace == "minecraft":
        raise SpecError("'pack.namespace' must be a lowercase custom namespace (not 'minecraft').")
    norm_pack = {
        "name": name,
        "namespace": namespace,
        "author": str(pack.get("author", "unknown")),
        "version": str(pack.get("version", "1.0")),
        "description": str(pack.get("description", f"{name} custom content")),
    }

    items = spec.get("items")
    if not isinstance(items, list) or not items:
        raise SpecError("'items' must be a non-empty list.")
    if len(items) > MAX_ITEMS:
        raise SpecError(f"At most {MAX_ITEMS} items per spec.")
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for index, item in enumerate(items):
        where = f"items[{index}]"
        if not isinstance(item, dict):
            raise SpecError(f"{where} must be an object.")
        item_id = item.get("id")
        if not isinstance(item_id, str) or not _ID_RE.match(item_id):
            raise SpecError(f"{where}.id must match [a-z0-9_-]+.")
        if item_id in seen:
            raise SpecError(f"Duplicate item id {item_id!r}.")
        seen.add(item_id)
        kind = item.get("kind", "item")
        if kind not in SUPPORTED_KINDS:
            raise SpecError(f"{where}.kind must be one of {SUPPORTED_KINDS}.")
        material = item.get("material", "paper")
        if not isinstance(material, str) or not _MATERIAL_RE.match(material):
            raise SpecError(f"{where}.material must be a Bukkit material name like 'paper'.")
        lore = item.get("lore", [])
        if not isinstance(lore, list) or not all(isinstance(line, str) for line in lore):
            raise SpecError(f"{where}.lore must be a list of strings.")
        display = item.get("display_name")
        if display is not None and not isinstance(display, str):
            raise SpecError(f"{where}.display_name must be a string (MiniMessage allowed).")
        norm: dict[str, Any] = {
            "id": item_id,
            "kind": kind,
            "material": material.lower(),
            "display_name": display,
            "lore": list(lore),
            "texture": None,
            "model": None,
            "modelengine_model": None,
        }
        if item.get("texture") is not None:
            norm["texture"] = _resource_ref(item["texture"], f"{where}.texture", namespace)
        if item.get("model") is not None:
            norm["model"] = _resource_ref(item["model"], f"{where}.model", namespace)
        if norm["texture"] and norm["model"]:
            raise SpecError(f"{where}: set either 'texture' or 'model', not both.")
        if kind == "block":
            if not (norm["texture"] or norm["model"]):
                raise SpecError(f"{where}: blocks need 'texture' or 'model'.")
            hardness = item.get("hardness")
            if hardness is not None and (not _is_finite_number(hardness) or hardness < 0):
                raise SpecError(f"{where}.hardness must be a non-negative number.")
            norm["hardness"] = hardness
        if kind == "furniture":
            me_model = item.get("modelengine_model")
            if me_model is not None:
                if not isinstance(me_model, str) or not re.fullmatch(r"[a-z0-9_\-]+", me_model):
                    raise SpecError(f"{where}.modelengine_model must match [a-z0-9_-]+.")
                norm["modelengine_model"] = me_model
            if not (norm["texture"] or norm["model"] or me_model):
                raise SpecError(f"{where}: furniture needs 'model', 'texture' or 'modelengine_model'.")
            hitbox = item.get("hitbox", "solid")
            if hitbox not in ("solid", "none"):
                raise SpecError(f"{where}.hitbox must be 'solid' or 'none'.")
            norm["hitbox"] = hitbox
            norm["seat"] = _vec(item["seat"], f"{where}.seat") if item.get("seat") is not None else None
        elif item.get("modelengine_model") is not None:
            raise SpecError(f"{where}: 'modelengine_model' is only valid for kind 'furniture'.")
        out.append(norm)
    return {"pack": norm_pack, "items": out}


# --------------------------------------------------------------------------- source pack


def collect_pack_files(pack_dir: str | Path) -> dict[str, bytes]:
    """Read a vanilla resource pack folder into {posix relative path: bytes} (assets/ + pack.mcmeta)."""
    root = Path(pack_dir)
    if not root.is_dir():
        raise SpecError(f"Resource pack folder not found: {pack_dir}")
    assets = root / "assets"
    if not assets.is_dir():
        raise SpecError(f"Resource pack folder has no assets/ directory: {pack_dir}")
    files: dict[str, bytes] = {}
    total = 0
    real_root = os.path.realpath(root)
    candidates = [p for p in assets.rglob("*") if p.is_file()]
    if (root / "pack.mcmeta").is_file():
        candidates.append(root / "pack.mcmeta")
    for path in sorted(candidates):
        # Reject symlinks and anything (e.g. a Windows junction) that resolves outside the pack folder.
        if path.is_symlink() or os.path.commonpath([real_root, os.path.realpath(path)]) != real_root:
            raise SpecError(f"Links leaving the source pack are not allowed: {path}")
        rel = path.relative_to(root).as_posix()
        data = path.read_bytes()
        total += len(data)
        files[rel] = data
        if len(files) > MAX_PACK_FILES or total > MAX_PACK_BYTES:
            raise SpecError("Source pack exceeds the 20k files / 512 MiB safety bound.")
    return files


def _check_refs(spec: dict[str, Any], pack_files: dict[str, bytes]) -> list[str]:
    problems: list[str] = []
    for item in spec["items"]:
        if item["texture"]:
            ns, path = item["texture"]
            if f"assets/{ns}/textures/{path}.png" not in pack_files:
                problems.append(f"{item['id']}: texture assets/{ns}/textures/{path}.png missing from pack")
        if item["model"]:
            ns, path = item["model"]
            if f"assets/{ns}/models/{path}.json" not in pack_files:
                problems.append(f"{item['id']}: model assets/{ns}/models/{path}.json missing from pack")
    return problems


def _ref(ref: tuple[str, str]) -> str:
    return f"{ref[0]}:{ref[1]}"


# --------------------------------------------------------------------------- Nexo


def build_nexo_items(spec: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Return (Nexo items YAML tree, warnings)."""
    tree: dict[str, Any] = {}
    warnings: list[str] = []
    for item in spec["items"]:
        if item["kind"] == "furniture" and item["modelengine_model"] and not (item["model"] or item["texture"]):
            raise SpecError(
                f"{item['id']}: Nexo furniture needs a 'model' or 'texture'; a ModelEngine-only furniture "
                "element is a CraftEngine feature and is not emitted for Nexo."
            )
        entry: dict[str, Any] = {}
        if item["display_name"] is not None:
            entry["itemname"] = item["display_name"]
        entry["material"] = item["material"].upper()
        if item["lore"]:
            entry["lore"] = item["lore"]
        pack: dict[str, Any] = {}
        if item["kind"] == "block":
            if item["model"]:
                # The NoteBlock page only documents the generated parent_model + texture path,
                # where Mechanics.custom_block.model is the item id. A prebuilt block model is not mapped.
                raise SpecError(
                    f"{item['id']}: Nexo blocks are emitted only from a 'texture' (parent_model block/cube_all); "
                    "a prebuilt block 'model' is not supported for Nexo by this generator."
                )
            pack["parent_model"] = "block/cube_all"
            pack["texture"] = _ref(item["texture"])
            entry["Pack"] = pack
            entry["Mechanics"] = {"custom_block": {"type": "NOTEBLOCK", "model": item["id"]}}
            if item.get("hardness") is not None:
                warnings.append(f"{item['id']}: 'hardness' is not emitted for Nexo (no verified key on the NoteBlock page).")
        else:
            if item["model"]:
                pack["model"] = _ref(item["model"])
            elif item["texture"]:
                pack["texture"] = _ref(item["texture"])
            if pack:
                entry["Pack"] = pack
            if item["kind"] == "furniture":
                furniture: dict[str, Any] = {}
                if item["hitbox"] == "solid":
                    furniture["hitbox"] = {"barriers": ["0,0,0"]}
                entry["Mechanics"] = {"furniture": furniture}
                if item["seat"]:
                    warnings.append(f"{item['id']}: seats are not emitted for Nexo (seat mechanic not mapped by this generator).")
                if item["modelengine_model"]:
                    warnings.append(f"{item['id']}: 'modelengine_model' ignored for Nexo; the Pack model is used instead.")
        tree[item["id"]] = entry
    return tree, warnings


def generate_nexo(spec: dict[str, Any], pack_files: dict[str, bytes]) -> tuple[dict[str, bytes], list[str]]:
    name = spec["pack"]["name"]
    tree, warnings = build_nexo_items(spec)
    header = f"# Generated by minecraftkit custom_content_generator for pack {name}\n"
    files = {f"{NEXO_ROOT}/items/{name}/{name}.yml": (header + dump_yaml(tree)).encode("utf-8")}
    for rel, data in pack_files.items():
        files[f"{NEXO_ROOT}/pack/external_packs/{name}/{rel}"] = data
    return files, warnings


# --------------------------------------------------------------------------- CraftEngine


def build_craftengine_config(spec: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Return (CraftEngine configuration YAML tree, warnings)."""
    ns = spec["pack"]["namespace"]
    items: dict[str, Any] = {}
    warnings: list[str] = []
    for item in spec["items"]:
        full_id = f"{ns}:{item['id']}"
        entry: dict[str, Any] = {"material": item["material"]}
        data: dict[str, Any] = {}
        if item["display_name"] is not None:
            data["item_name"] = item["display_name"]
        if item["lore"]:
            data["lore"] = item["lore"]
        if data:
            entry["data"] = data
        if item["kind"] == "block":
            state: dict[str, Any] = {"auto_state": "note_block"}
            if item["texture"]:
                state["texture"] = _ref(item["texture"])
                # The generated cube model shares the texture's path (first_block step 6).
                entry["model"] = _ref(item["texture"])
            else:
                state["model"] = _ref(item["model"])
                entry["model"] = _ref(item["model"])
            block: dict[str, Any] = {"state": state}
            if item.get("hardness") is not None:
                block["settings"] = {"hardness": item["hardness"]}
            block["loot"] = {"template": "default:loot_table/self"}
            entry["behavior"] = {"type": "block_item", "block": block}
        else:
            if item["model"]:
                entry["model"] = _ref(item["model"])
            elif item["texture"]:
                entry["texture"] = _ref(item["texture"])
            if item["kind"] == "furniture":
                if item["modelengine_model"]:
                    element: dict[str, Any] = {"type": "model_engine", "model": item["modelengine_model"]}
                    if not (item["model"] or item["texture"]):
                        warnings.append(f"{full_id}: no model/texture, so the furniture item icon is the plain material.")
                else:
                    element = {"item": full_id}
                variant: dict[str, Any] = {"elements": [element]}
                if item["hitbox"] == "solid":
                    hitbox: dict[str, Any] = {"position": "0,0,0", "type": "shulker"}
                    if item["seat"]:
                        hitbox.update({"blocks_building": True, "interactive": True, "interaction_entity": True, "seats": [item["seat"]]})
                    variant["hitboxes"] = [hitbox]
                elif item["seat"]:
                    warnings.append(f"{full_id}: 'seat' needs hitbox 'solid'; seat skipped.")
                entry["behavior"] = {
                    "type": "furniture_item",
                    "rules": {"ground": {"rotation": "four", "alignment": "center"}},
                    "furniture": {
                        "variants": {"ground": variant},
                        "loot": {"template": "default:loot_table/furniture", "arguments": {"item": full_id}},
                    },
                }
        items[full_id] = entry
    return {"items": items}, warnings


def generate_craftengine(spec: dict[str, Any], pack_files: dict[str, bytes]) -> tuple[dict[str, bytes], list[str]]:
    pack = spec["pack"]
    name = pack["name"]
    base = f"{CRAFTENGINE_ROOT}/resources/{name}"
    tree, warnings = build_craftengine_config(spec)
    pack_yml = {k: pack[k] for k in ("author", "version", "description", "namespace")}
    header = f"# Generated by minecraftkit custom_content_generator for pack {name}\n"
    files = {
        f"{base}/pack.yml": dump_yaml(pack_yml).encode("utf-8"),
        f"{base}/configuration/{name}.yml": (header + dump_yaml(tree)).encode("utf-8"),
    }
    for rel, data in pack_files.items():
        if rel.startswith("assets/"):
            files[f"{base}/resourcepack/{rel}"] = data
    for item in spec["items"]:
        if item["texture"]:
            folder = item["texture"][1].split("/", 1)[0]
            if folder not in ("item", "block"):
                warnings.append(
                    f"{item['id']}: texture is outside textures/item or textures/block; "
                    "CraftEngine docs state the atlas only loads those two directories."
                )
    return files, warnings


# --------------------------------------------------------------------------- ItemsAdder


def _ia_ref(ref: tuple[str, str], namespace: str, item_id: str) -> str:
    # The modern-items page only shows namespace-relative paths, so foreign namespaces are refused.
    if ref[0] != namespace:
        raise SpecError(
            f"{item_id}: ItemsAdder graphics paths are namespace-relative; '{ref[0]}:{ref[1]}' is outside "
            f"namespace '{namespace}' and is not emitted."
        )
    return ref[1]


def build_itemsadder_config(spec: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Return (ItemsAdder config YAML tree, warnings) using the 1.21.4+ 'graphics' item method."""
    ns = spec["pack"]["namespace"]
    items: dict[str, Any] = {}
    warnings: list[str] = []
    for item in spec["items"]:
        if item["kind"] == "furniture" and item["modelengine_model"] and not (item["model"] or item["texture"]):
            raise SpecError(f"{item['id']}: ModelEngine-only furniture is not emitted for ItemsAdder.")
        entry: dict[str, Any] = {}
        if item["display_name"] is not None:
            entry["name"] = item["display_name"]
        if item["lore"]:
            entry["lore"] = item["lore"]
        entry["material"] = item["material"].upper()
        graphics: dict[str, Any] = {}
        if item["model"]:
            graphics["model"] = _ia_ref(item["model"], ns, item["id"])
        elif item["texture"]:
            graphics["texture"] = _ia_ref(item["texture"], ns, item["id"])
        if graphics:
            entry["graphics"] = graphics
        if item["kind"] == "block":
            block: dict[str, Any] = {"placed_model": {"type": "REAL_NOTE"}}
            if item.get("hardness") is not None:
                block["hardness"] = item["hardness"]
            entry["behaviours"] = {"block": block}
        elif item["kind"] == "furniture":
            entry["behaviours"] = {"furniture": {"solid": item["hitbox"] == "solid"}}
            if item["seat"]:
                warnings.append(f"{item['id']}: seats are not emitted for ItemsAdder.")
            if item["modelengine_model"]:
                warnings.append(f"{item['id']}: 'modelengine_model' ignored for ItemsAdder; the graphics model is used.")
        items[item["id"]] = entry
    warnings.append("ItemsAdder 'graphics' requires ItemsAdder 4.0.13+ and 1.21.4+ clients (modern items page).")
    return {"info": {"namespace": ns}, "items": items}, warnings


def generate_itemsadder(spec: dict[str, Any], pack_files: dict[str, bytes]) -> tuple[dict[str, bytes], list[str]]:
    pack = spec["pack"]
    base = f"{ITEMSADDER_ROOT}/contents/{pack['namespace']}"
    tree, warnings = build_itemsadder_config(spec)
    header = f"# Generated by minecraftkit custom_content_generator for pack {pack['name']}\n"
    files = {f"{base}/configs/{pack['name']}.yml": (header + dump_yaml(tree)).encode("utf-8")}
    for rel, data in pack_files.items():
        if rel.startswith("assets/"):
            files[f"{base}/resourcepack/{rel}"] = data
    return files, warnings


# --------------------------------------------------------------------------- entry point


def generate(spec_raw: Any, pack_dir: str | Path, platforms: list[str] | tuple[str, ...]) -> dict[str, Any]:
    """Validate inputs and return {'files': {rel: bytes}, 'warnings': [...], 'summary': {...}}."""
    if not platforms:
        raise SpecError("At least one platform is required.")
    for platform in platforms:
        if platform not in SUPPORTED_PLATFORMS:
            raise SpecError(f"Unsupported platform {platform!r}; supported: {SUPPORTED_PLATFORMS}.")
    spec = normalize_spec(spec_raw)
    pack_files = collect_pack_files(pack_dir)
    problems = _check_refs(spec, pack_files)
    if problems:
        raise SpecError("Spec references files missing from the pack: " + "; ".join(problems))
    files: dict[str, bytes] = {}
    warnings: list[str] = []
    per_platform: dict[str, Any] = {}
    for platform in dict.fromkeys(platforms):
        gen = {"nexo": generate_nexo, "craftengine": generate_craftengine, "itemsadder": generate_itemsadder}[platform]
        out, warn = gen(spec, pack_files)
        files.update(out)
        warnings.extend(f"[{platform}] {w}" for w in warn)
        per_platform[platform] = {
            "file_count": len(out),
            "config_files": sorted(p for p in out if p.endswith(".yml")),
            "reload_command": RELOAD_COMMANDS[platform],
        }
    return {
        "files": files,
        "warnings": warnings,
        "summary": {"pack": spec["pack"], "item_count": len(spec["items"]), "platforms": per_platform},
    }

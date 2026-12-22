"""Read and write ``data/api-index.json``, the index of the supplied RPG plugins' public API.

The file stores only what cannot be worked out: names, descriptors, access and the few values that
differ from the rule. ``expand`` rebuilds the full records that ``query_api``, the MCP tools and the
validator work with, so nothing else needs to know the stored form.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from catalog_io import strict_json_file
from java_classfile import descriptor_type, method_descriptor

RELATIVE = "data/api-index.json"
COMPACT_VERSION = 2


def _simple(owner: str) -> str:
    return owner.rsplit(".", 1)[-1].split("$")[-1]


def _member(plugin: str, owner: str, suffix: str, name: str, descriptor: str) -> dict[str, Any]:
    """The record a member has when nothing about it is unusual."""
    if descriptor.startswith("("):
        parameters, return_type = method_descriptor(descriptor)
        kind = "constructor" if name == "<init>" else "method"
    else:
        parameters, return_type = [], descriptor_type(descriptor)[0]
        kind = "field"
    return {
        "id": f"{plugin}:{owner}{suffix}#{name}{descriptor}",
        "kind": kind,
        "name": _simple(owner) if kind == "constructor" else name,
        "jvm_name": name,
        "visibility": "public",
        "modifiers": ["public"],
        "descriptor": descriptor,
        "generic_signature": None,
        "parameters": parameters,
        "return_type": return_type,
        "throws": [],
        "constant": None,
        "deprecated": False,
        "synthetic": False,
        "bridge": False,
    }


def _class(plugin: str, name: str, release: int) -> dict[str, Any]:
    """The record a class has when nothing about it is unusual."""
    path = name.replace(".", "/")
    return {
        "id": f"{plugin}:{name}" + (f"@java{release}" if release else ""),
        "plugin": plugin,
        "origin": "plugin-owned",
        "name": name,
        "package": name.rsplit(".", 1)[0] if "." in name else "",
        "simple_name": name.rsplit(".", 1)[-1],
        "kind": "class",
        "visibility": "public",
        "modifiers": ["public"],
        "major_version": 65,
        "java_release": release,
        "super": "java.lang.Object",
        "interfaces": [],
        "generic_signature": None,
        "deprecated": False,
        "jar_entry": (f"META-INF/versions/{release}/" if release else "") + path + ".class",
        "source_path": path.split("$", 1)[0] + ".java",
    }


def _differences(record: dict[str, Any], usual: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in record.items()
            if key != "members" and (key not in usual or usual[key] != value or type(usual[key]) is not type(value))}


def compact(index: dict[str, Any]) -> dict[str, Any]:
    """Return the stored form of a full index."""
    plugins = []
    for plugin in index["plugins"]:
        classes = []
        for record in plugin["classes"]:
            name, release = record["name"], record["java_release"]
            suffix = f"@java{release}" if release else ""
            members = []
            for member in record["members"]:
                jvm_name, descriptor = member["jvm_name"], member["descriptor"]
                other = _differences(member, _member(plugin["name"], name, suffix, jvm_name, descriptor))
                members.append([jvm_name, descriptor, other] if other else [jvm_name, descriptor])
            classes.append([name, release, _differences(record, _class(plugin["name"], name, release)), members])
        plugins.append({**plugin, "classes": classes})
    return {**index, "schema_version": COMPACT_VERSION, "plugins": plugins}


def expand(document: dict[str, Any]) -> dict[str, Any]:
    """Return the full index; a document that is already full is returned unchanged."""
    if document.get("schema_version") != COMPACT_VERSION:
        return document
    plugins = []
    for plugin in document["plugins"]:
        classes = []
        for name, release, other, raw_members in plugin["classes"]:
            suffix = f"@java{release}" if release else ""
            members = [{**_member(plugin["name"], name, suffix, raw[0], raw[1]), **(raw[2] if len(raw) > 2 else {})}
                       for raw in raw_members]
            classes.append({**_class(plugin["name"], name, release), **other, "members": members})
        plugins.append({**plugin, "classes": classes})
    return {**document, "schema_version": 1, "plugins": plugins}


def load(path: Path) -> dict[str, Any]:
    """Read an index file in either form."""
    return expand(strict_json_file(path))


def dumps(index: dict[str, Any]) -> str:
    """The stored text: one class per line, so that a new extraction gives a readable diff."""
    document = compact(index)
    head = {key: value for key, value in document.items() if key != "plugins"}
    parts = []
    for plugin in document["plugins"]:
        meta = json.dumps({key: value for key, value in plugin.items() if key != "classes"}, ensure_ascii=False, sort_keys=True)
        rows = ",\n".join(json.dumps(row, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))
                          for row in plugin["classes"])
        parts.append(f'{meta[:-1]}, "classes": [\n{rows}\n]}}')
    return json.dumps(head, ensure_ascii=False, sort_keys=True)[:-1] + ', "plugins": [\n' + ",\n".join(parts) + "\n]}\n"

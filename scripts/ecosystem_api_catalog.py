"""Load, expand, and validate the server-ecosystem plugin API catalog.

The deep RPG catalog (``data/api-index.json``) is built from licensed local jars.
This second catalog covers widely deployed server plugins (permissions, economy,
placeholders, regions, NPCs, holograms, packets, models, items, ...) and is built
only from publicly published Maven artifacts whose SHA-256 is pinned in
``data/ecosystem-api-sources.json``.

The generated index (``data/ecosystem-api-index.json``) stores a compact record
per class and member. :func:`expand_index` turns it back into the exact shape of
``api-index.json`` so ``query_api.iter_records`` and the MCP inspect/search tools
can treat both catalogs identically.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from catalog_io import require_https_url, require_kebab_id, strict_json_file
from java_classfile import descriptor_type, method_descriptor, modifiers, visibility

SOURCES_RELATIVE = "data/ecosystem-api-sources.json"
INDEX_RELATIVE = "data/ecosystem-api-index.json"
CATALOG_NAME = "ecosystem"

SHA256 = re.compile(r"[0-9a-f]{64}")
MAVEN_COORDINATE = re.compile(r"[A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+:[A-Za-z0-9_.+-]+")
# "fqcn" or "fqcn#member" where member is a JVM method/field name (or <init>).
SYMBOL = re.compile(r"([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)+)(?:#([A-Za-z_$<][\w$<>]*))?")
CLASS_KINDS = ("annotation", "class", "enum", "interface", "record")
INTEGRATION_KEYS = ("entry_points", "events", "services")
PLUGIN_KEYS = {
    "id", "name", "version", "category", "license", "plugin_yml_name", "descriptor_evidence", "source_url",
    "docs_url", "artifacts", "namespace_prefixes", "excluded_prefixes", "integration",
}


def expand_member(plugin: str, owner: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Rebuild one ``api-index.json`` member record from its compact form."""
    access = int(raw["a"])
    descriptor = str(raw["d"])
    jvm_name = str(raw["n"])
    if raw.get("f"):
        kind = "field"
        parameters: list[str] = []
        return_type, _ = descriptor_type(descriptor)
        display = jvm_name
    else:
        kind = "constructor" if jvm_name == "<init>" else "method"
        parameters, return_type = method_descriptor(descriptor)
        display = owner.rsplit(".", 1)[-1].split("$")[-1] if kind == "constructor" else jvm_name
    return {
        "id": f"{plugin}:{owner}#{jvm_name}{descriptor}",
        "kind": kind,
        "name": display,
        "jvm_name": jvm_name,
        "visibility": visibility(access),
        "modifiers": modifiers(access, member_kind=kind),
        "descriptor": descriptor,
        "generic_signature": raw.get("s"),
        "parameters": parameters,
        "return_type": return_type,
        "throws": list(raw.get("x", [])),
        "constant": raw.get("c"),
        "deprecated": bool(raw.get("dep", False)),
        "synthetic": False,
        "bridge": False,
    }


def expand_class(plugin: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Rebuild one ``api-index.json`` class record from its compact form."""
    name = str(raw["n"])
    access = int(raw["a"])
    return {
        "id": f"{plugin}:{name}",
        "plugin": plugin,
        "catalog": CATALOG_NAME,
        "origin": "plugin-owned",
        "name": name,
        "package": name.rsplit(".", 1)[0] if "." in name else "",
        "simple_name": name.rsplit(".", 1)[-1],
        "kind": raw["k"],
        "visibility": visibility(access),
        "modifiers": modifiers(access),
        "major_version": raw["mj"],
        "java_release": 0,
        "super": raw.get("sup"),
        "interfaces": list(raw.get("if", [])),
        "generic_signature": raw.get("s"),
        "deprecated": bool(raw.get("dep", False)),
        "artifact": raw["art"],
        "jar_entry": name.replace(".", "/") + ".class",
        "source_path": None,
        "members": [expand_member(plugin, name, member) for member in raw.get("m", [])],
    }


def expand_index(compact: dict[str, Any]) -> dict[str, Any]:
    """Return an ``api-index.json``-compatible document for the ecosystem catalog."""
    plugins = []
    for plugin in compact["plugins"]:
        name = plugin["name"]
        plugins.append({
            "name": name,
            "catalog": CATALOG_NAME,
            "version": plugin["version"],
            "artifacts": plugin["artifacts"],
            "namespace_prefixes": plugin["namespace_prefixes"],
            "plugin_descriptor": plugin.get("plugin_descriptor"),
            "classes": [expand_class(name, raw) for raw in plugin["classes"]],
        })
    return {"schema_version": 1, "generated_from": compact.get("generated_from", ""), "plugins": plugins}


def load_expanded_index(root: Path) -> dict[str, Any]:
    return expand_index(strict_json_file(root / INDEX_RELATIVE))


def load_sources(root: Path) -> dict[str, Any]:
    return strict_json_file(root / SOURCES_RELATIVE)


def _string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value


def _prefixes(value: Any, label: str, *, allow_empty: bool) -> list[str]:
    if not isinstance(value, list) or (not value and not allow_empty):
        raise ValueError(f"{label} must be a{'n' if allow_empty else ' non-empty'} array")
    for item in value:
        if not isinstance(item, str) or not re.fullmatch(r"[a-z][\w]*(?:\.[\w$]+)*", item, re.IGNORECASE):
            raise ValueError(f"{label} contains an invalid Java package/class prefix: {item!r}")
    return value


def validate_sources_document(document: Any) -> list[dict[str, Any]]:
    """Validate the curated source/integration document; raise ``ValueError`` on the first defect."""
    if not isinstance(document, dict) or document.get("schema_version") != 1:
        raise ValueError("ecosystem sources schema_version must be 1")
    _string(document.get("retrieved"), "retrieved")
    plugins = document.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        raise ValueError("ecosystem sources must list plugins")
    ids: list[str] = []
    for plugin in plugins:
        if not isinstance(plugin, dict) or set(plugin) != PLUGIN_KEYS:
            missing = PLUGIN_KEYS - set(plugin) if isinstance(plugin, dict) else PLUGIN_KEYS
            raise ValueError(f"ecosystem plugin record has wrong keys (missing {sorted(missing)})")
        plugin_id = require_kebab_id(plugin["id"], label="plugin id")
        ids.append(plugin_id)
        for key in ("name", "version", "category", "license"):
            _string(plugin[key], f"{plugin_id}.{key}")
        # plugin_yml_name is null unless a shipped descriptor or the plugin's own source proves it.
        if plugin["plugin_yml_name"] is not None:
            _string(plugin["plugin_yml_name"], f"{plugin_id}.plugin_yml_name")
            evidence = _string(plugin["descriptor_evidence"], f"{plugin_id}.descriptor_evidence")
            if evidence != "artifact":
                require_https_url(evidence, label=f"{plugin_id}.descriptor_evidence")
        elif plugin["descriptor_evidence"] is not None:
            raise ValueError(f"{plugin_id}.descriptor_evidence must be null when plugin_yml_name is null")
        require_https_url(plugin["source_url"], label=f"{plugin_id}.source_url")
        require_https_url(plugin["docs_url"], label=f"{plugin_id}.docs_url")
        _prefixes(plugin["namespace_prefixes"], f"{plugin_id}.namespace_prefixes", allow_empty=False)
        _prefixes(plugin["excluded_prefixes"], f"{plugin_id}.excluded_prefixes", allow_empty=True)
        artifacts = plugin["artifacts"]
        if not isinstance(artifacts, list) or not artifacts:
            raise ValueError(f"{plugin_id}.artifacts must be a non-empty array")
        for artifact in artifacts:
            if not isinstance(artifact, dict) or set(artifact) != {"coordinate", "url", "sha256"}:
                raise ValueError(f"{plugin_id} artifact must have coordinate, url, sha256")
            if not MAVEN_COORDINATE.fullmatch(str(artifact["coordinate"])):
                raise ValueError(f"{plugin_id} artifact coordinate is not group:artifact:version")
            require_https_url(artifact["url"], label=f"{plugin_id} artifact url")
            if not str(artifact["url"]).endswith(".jar"):
                raise ValueError(f"{plugin_id} artifact url must point at a .jar")
            if not SHA256.fullmatch(str(artifact["sha256"])):
                raise ValueError(f"{plugin_id} artifact sha256 must be 64 lowercase hex characters")
        integration = plugin["integration"]
        if not isinstance(integration, dict) or set(integration) != {*INTEGRATION_KEYS, "notes"}:
            raise ValueError(f"{plugin_id}.integration must have {sorted({*INTEGRATION_KEYS, 'notes'})}")
        for key in INTEGRATION_KEYS:
            entries = integration[key]
            if not isinstance(entries, list):
                raise ValueError(f"{plugin_id}.integration.{key} must be an array")
            for entry in entries:
                if not isinstance(entry, dict) or set(entry) != {"symbol", "usage"}:
                    raise ValueError(f"{plugin_id}.integration.{key} entries need symbol and usage")
                if not SYMBOL.fullmatch(str(entry["symbol"])):
                    raise ValueError(f"{plugin_id} symbol is malformed: {entry['symbol']!r}")
                _string(entry["usage"], f"{plugin_id} usage")
        if not integration["entry_points"]:
            raise ValueError(f"{plugin_id} must document at least one verified entry point")
        notes = integration["notes"]
        if not isinstance(notes, list) or not all(isinstance(note, str) and note.strip() for note in notes):
            raise ValueError(f"{plugin_id}.integration.notes must be strings")
    if ids != sorted(ids) or len(set(ids)) != len(ids):
        raise ValueError("ecosystem plugin ids must be unique and sorted")
    return plugins


def symbol_exists(expanded_plugin: dict[str, Any], symbol: str) -> bool:
    """True when ``fqcn`` or ``fqcn#member`` is a public/protected symbol in the plugin's bytecode."""
    match = SYMBOL.fullmatch(symbol)
    if match is None:
        return False
    owner, member = match.group(1), match.group(2)
    for record in expanded_plugin["classes"]:
        if record["name"] != owner:
            continue
        if member is None:
            return True
        return any(item["jvm_name"] == member for item in record["members"])
    return False


def validate_catalog(root: Path) -> list[str]:
    """Cross-check sources, pinned artifacts, and every curated symbol against the generated index."""
    errors: list[str] = []
    try:
        sources = validate_sources_document(load_sources(root))
        compact = strict_json_file(root / INDEX_RELATIVE)
    except (OSError, UnicodeError, ValueError) as error:
        return [f"ecosystem catalog invalid: {error}"]
    if not isinstance(compact, dict) or compact.get("schema_version") != 1 or not isinstance(compact.get("plugins"), list):
        return ["ecosystem API index schema is invalid"]
    try:
        expanded = {plugin["name"]: plugin for plugin in expand_index(compact)["plugins"]}
    except (KeyError, TypeError, ValueError) as error:
        return [f"ecosystem API index cannot be expanded: {type(error).__name__}: {error}"]
    if set(expanded) != {plugin["name"] for plugin in sources}:
        errors.append("ecosystem index plugins do not match the curated sources")
    for source in sources:
        plugin = expanded.get(source["name"])
        if plugin is None:
            continue
        if plugin["version"] != source["version"] or plugin["artifacts"] != source["artifacts"]:
            errors.append(f"{source['name']}: index was generated from different pinned artifacts")
        if not plugin["classes"]:
            errors.append(f"{source['name']}: no public types were indexed")
        descriptor = plugin.get("plugin_descriptor")
        if source["descriptor_evidence"] == "artifact":
            if not descriptor or descriptor.get("name") != source["plugin_yml_name"]:
                errors.append(f"{source['name']}: plugin_yml_name does not match the artifact's plugin.yml")
        elif descriptor and source["plugin_yml_name"] not in (None, descriptor.get("name")):
            errors.append(f"{source['name']}: plugin_yml_name contradicts the artifact's plugin.yml")
        kinds = {record["kind"] for record in plugin["classes"]}
        if not kinds.issubset(CLASS_KINDS):
            errors.append(f"{source['name']}: unknown class kinds {sorted(kinds - set(CLASS_KINDS))}")
        for key in INTEGRATION_KEYS:
            for entry in source["integration"][key]:
                if not symbol_exists(plugin, entry["symbol"]):
                    errors.append(f"{source['name']}: curated symbol not found in bytecode: {entry['symbol']}")
    return errors

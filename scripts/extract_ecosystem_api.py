"""Build ``data/ecosystem-api-index.json`` from SHA-256-pinned public Maven artifacts.

Every artifact listed in ``data/ecosystem-api-sources.json`` is downloaded (or read
from ``--cache``), checked against its pinned SHA-256, and parsed as JVM bytecode.
Only public/protected, non-synthetic types and members inside the plugin's own
namespace are recorded; relocated third-party libraries and multi-release
``META-INF/versions`` overlays are skipped.

Usage::

    python scripts/extract_ecosystem_api.py --cache /path/to/jar-cache
    python scripts/extract_ecosystem_api.py --cache /path/to/jar-cache --offline
    python scripts/extract_ecosystem_api.py --cache ... --plugin LuckPerms --check
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import struct
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from ecosystem_api_catalog import INDEX_RELATIVE, SOURCES_RELATIVE, validate_sources_document
from extract_api import class_kind, normalized_constant
from java_classfile import ClassFormatError, parse_class, visibility

ROOT = Path(__file__).resolve().parents[1]
USER_AGENT = "minecraftkit-catalog-builder"
MAX_JAR_BYTES = 64 * 1024 * 1024
SYNTHETIC = 0x1000
BRIDGE = 0x0040


def in_scope(name: str, prefixes: tuple[str, ...]) -> bool:
    """Match a package prefix, an exact class, or a nested class of an exact class prefix."""
    return any(name == prefix or name.startswith((prefix + ".", prefix + "$")) for prefix in prefixes)


def read_descriptor(jar_bytes: bytes) -> dict[str, Any] | None:
    """Return name/main/api-version/folia-supported from a shipped plugin.yml, if any."""
    with zipfile.ZipFile(io.BytesIO(jar_bytes)) as archive:
        for entry in ("paper-plugin.yml", "plugin.yml"):
            if entry not in archive.namelist():
                continue
            text = archive.read(entry).decode("utf-8", errors="replace")
            fields: dict[str, Any] = {"file": entry}
            for key in ("name", "main", "api-version", "folia-supported"):
                pattern = r"(?m)^" + re.escape(key) + r":[ \t]*['\"]?([^'\"\r\n#]+?)['\"]?[ \t]*(?:#.*)?$"
                match = re.search(pattern, text)
                if match:
                    value = match.group(1).strip()
                    fields[key] = value.lower() == "true" if key == "folia-supported" else value
            return fields
    return None


def fetch_artifact(artifact: dict[str, str], cache: Path, *, offline: bool) -> bytes:
    """Return the pinned jar bytes, downloading into ``cache`` when allowed."""
    target = cache / artifact["url"].rsplit("/", 1)[-1]
    if target.is_file():
        payload = target.read_bytes()
    elif offline:
        raise FileNotFoundError(f"{artifact['coordinate']} is not cached at {target} and --offline was given")
    else:
        request = urllib.request.Request(artifact["url"], headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                payload = response.read(MAX_JAR_BYTES + 1)
        except (urllib.error.URLError, TimeoutError) as error:
            raise RuntimeError(f"download failed for {artifact['coordinate']}: {error}") from error
        if len(payload) > MAX_JAR_BYTES:
            raise RuntimeError(f"{artifact['coordinate']} exceeds {MAX_JAR_BYTES} bytes")
    digest = hashlib.sha256(payload).hexdigest()
    if digest != artifact["sha256"]:
        raise RuntimeError(
            f"SHA-256 mismatch for {artifact['coordinate']}: pinned {artifact['sha256']}, got {digest}"
        )
    if not target.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    return payload


def compact_member(raw: dict[str, Any], *, field: bool) -> dict[str, Any]:
    record: dict[str, Any] = {"n": raw["name"], "d": raw["descriptor"], "a": raw["access"]}
    if field:
        record["f"] = 1
        constant = normalized_constant(raw["constant"], raw["descriptor"])
        if constant is not None:
            record["c"] = constant
    if raw["signature"]:
        record["s"] = raw["signature"]
    if raw["exceptions"]:
        record["x"] = raw["exceptions"]
    if raw["deprecated"]:
        record["dep"] = True
    return record


def is_api_member(raw: dict[str, Any]) -> bool:
    access = raw["access"]
    return (
        visibility(access) in {"public", "protected"}
        and not access & SYNTHETIC
        and not access & BRIDGE
        and raw["name"] != "<clinit>"
    )


def extract_artifact(jar_bytes: bytes, coordinate: str, prefixes: tuple[str, ...], excluded: tuple[str, ...]) -> list[dict[str, Any]]:
    """Parse one jar and return compact public class records inside ``prefixes``."""
    classes: list[dict[str, Any]] = []
    with zipfile.ZipFile(io.BytesIO(jar_bytes)) as archive:
        for entry in sorted(archive.namelist()):
            if not entry.endswith(".class") or entry.startswith("META-INF/"):
                continue
            candidate = entry[:-6].replace("/", ".")
            if candidate.endswith(("module-info", "package-info")):
                continue
            if not in_scope(candidate, prefixes) or in_scope(candidate, excluded):
                continue
            try:
                parsed = parse_class(archive.read(entry))
            except (ClassFormatError, KeyError, ValueError, struct.error) as error:
                raise RuntimeError(f"{coordinate}: cannot parse {entry}: {error}") from error
            if parsed["name"] != candidate:
                raise RuntimeError(f"{coordinate}: ZIP entry {candidate} declares {parsed['name']}")
            if visibility(parsed["access"]) not in {"public", "protected"} or parsed["access"] & SYNTHETIC:
                continue
            members = [compact_member(raw, field=True) for raw in parsed["fields"] if is_api_member(raw)]
            members += [compact_member(raw, field=False) for raw in parsed["methods"] if is_api_member(raw)]
            members.sort(key=lambda item: (item["n"], item["d"]))
            record: dict[str, Any] = {
                "n": parsed["name"],
                "k": class_kind(parsed),
                "a": parsed["access"],
                "mj": parsed["major"],
                "art": coordinate,
                "m": members,
            }
            if parsed["super"] and parsed["super"] != "java.lang.Object":
                record["sup"] = parsed["super"]
            if parsed["interfaces"]:
                record["if"] = parsed["interfaces"]
            if parsed["signature"]:
                record["s"] = parsed["signature"]
            if parsed["deprecated"]:
                record["dep"] = True
            classes.append(record)
    return classes


def build_plugin(source: dict[str, Any], cache: Path, *, offline: bool) -> dict[str, Any]:
    prefixes = tuple(source["namespace_prefixes"])
    excluded = tuple(source["excluded_prefixes"])
    classes: list[dict[str, Any]] = []
    descriptor: dict[str, Any] | None = None
    for artifact in source["artifacts"]:
        jar = fetch_artifact(artifact, cache, offline=offline)
        classes.extend(extract_artifact(jar, artifact["coordinate"], prefixes, excluded))
        found = read_descriptor(jar)
        if found is not None:
            if descriptor is not None:
                raise RuntimeError(f"{source['name']}: more than one artifact ships a plugin descriptor")
            descriptor = {**found, "artifact": artifact["coordinate"]}
    names = [record["n"] for record in classes]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise RuntimeError(f"{source['name']}: types published by more than one artifact: {duplicates[:5]}")
    classes.sort(key=lambda record: record["n"])
    return {
        "name": source["name"],
        "version": source["version"],
        "artifacts": source["artifacts"],
        "namespace_prefixes": source["namespace_prefixes"],
        "excluded_prefixes": source["excluded_prefixes"],
        "plugin_descriptor": descriptor,
        "classes": classes,
    }


def render_index(plugins: list[dict[str, Any]]) -> str:
    """Serialize deterministically with one class per line so diffs stay reviewable."""
    def dump(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)

    lines = ['{"generated_from":"JVM class metadata of SHA-256-pinned public Maven artifacts",', '"plugins":[']
    for plugin_index, plugin in enumerate(plugins):
        header = {key: value for key, value in plugin.items() if key != "classes"}
        lines.append(dump(header)[:-1] + ',"classes":[')
        for class_index, record in enumerate(plugin["classes"]):
            lines.append(dump(record) + ("," if class_index < len(plugin["classes"]) - 1 else ""))
        lines.append("]}" + ("," if plugin_index < len(plugins) - 1 else ""))
    lines.append('],"schema_version":1}')
    text = "\n".join(lines) + "\n"
    json.loads(text)  # guard: the hand-assembled document must stay valid JSON
    return text


def summarize(plugin: dict[str, Any]) -> str:
    members = sum(len(record["m"]) for record in plugin["classes"])
    return f"{plugin['name']} {plugin['version']}: {len(plugin['classes'])} types, {members} members"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--cache", type=Path, required=True, help="Directory holding downloaded jars")
    parser.add_argument("--offline", action="store_true", help="Never download; require cached jars")
    parser.add_argument("--plugin", action="append", help="Only rebuild the named plugin(s); others are kept from the existing index")
    parser.add_argument("--check", action="store_true", help="Exit 1 if the regenerated index differs from the committed one")
    args = parser.parse_args()

    root = args.root.resolve()
    sources = validate_sources_document(json.loads((root / SOURCES_RELATIVE).read_text(encoding="utf-8")))
    index_path = root / INDEX_RELATIVE
    existing: dict[str, Any] = {}
    if args.plugin and index_path.is_file():
        existing = {item["name"]: item for item in json.loads(index_path.read_text(encoding="utf-8"))["plugins"]}
    selected = {value.casefold() for value in args.plugin or []}
    unknown = selected - {source["name"].casefold() for source in sources}
    if unknown:
        parser.error(f"unknown plugin(s): {sorted(unknown)}")

    plugins: list[dict[str, Any]] = []
    try:
        for source in sources:
            if selected and source["name"].casefold() not in selected:
                if source["name"] not in existing:
                    parser.error(f"{source['name']} is not in the existing index; rebuild it too")
                plugins.append(existing[source["name"]])
                continue
            plugin = build_plugin(source, args.cache, offline=args.offline)
            print(summarize(plugin))
            plugins.append(plugin)
    except (OSError, RuntimeError, zipfile.BadZipFile) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    text = render_index(plugins)
    if args.check:
        current = index_path.read_text(encoding="utf-8") if index_path.is_file() else ""
        if current != text:
            print(f"{INDEX_RELATIVE} is stale; rerun without --check", file=sys.stderr)
            return 1
        print(f"{INDEX_RELATIVE} is up to date")
        return 0
    index_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = index_path.with_suffix(".json.tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(index_path)
    print(f"wrote {INDEX_RELATIVE} ({len(text.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

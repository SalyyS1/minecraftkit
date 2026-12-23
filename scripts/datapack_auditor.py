#!/usr/bin/env python3
"""Static Minecraft 1.21+ / 26.x Datapack Integrity & Performance Auditor (DP-001..DP-005).

Validates a datapack directory (or inline pack.mcmeta + file map) before deploying to Paper/Folia:
  - DP-001: Deprecated plural folders (functions/, loot_tables/, recipes/, advancements/, predicates/, structures/) on pack_format >= 48 (MC 1.21+)
  - DP-002: Missing/malformed pack.mcmeta or pack_format mismatch for target Minecraft version
  - DP-003: Invalid JSON syntax in loot_table/recipe/advancement/tag/predicate files
  - DP-004: Performance & 1.21+ syntax hazards in .mcfunction (unbounded @e selectors, legacy NBT item syntax)
  - DP-005: Files in the form of an older version: from 26.3 on a server refuses to start with them, on 26.1 and 26.2 they load and do nothing
Numbers of versions come from mc_versions.py, the rules of DP-005 from pack_port.py. official_server.py asks the game itself.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import mc_versions

PLURAL_TO_SINGULAR = {
    "functions": "function",
    "loot_tables": "loot_table",
    "recipes": "recipe",
    "advancements": "advancement",
    "predicates": "predicate",
    "item_modifiers": "item_modifier",
    "structures": "structure",
}

OLDER_FORMATS = {"1.21": 48, "1.21.1": 48, "1.21.2": 57, "1.21.3": 57}      # before the first entry of data/versions.json
# Files that only stop working by themselves; every other kind belongs to a registry, and a broken registry stops the server.
ALONE = re.compile(r"data/[^/]+/(?:advancement|recipe|function)/")


def lowest_format(version: str) -> int:
    """The data pack format of a release. A version nobody knows yet counts like the newest one."""
    if version in OLDER_FORMATS:
        return OLDER_FORMATS[version]
    known = mc_versions.releases()
    named = version if version in known else next((v for v in reversed(known) if v.startswith(version + ".")), None)
    if named is None and re.fullmatch(mc_versions.NUMBER, version) and mc_versions.order(version) > mc_versions.order(known[-1]):
        named = known[-1]
    return mc_versions.release(named)["data"][0] if named else 48


def old_forms(root: Path, target: str) -> list[dict[str, Any]]:
    """Files that the version asked for cannot read, because they are written the way an older one wants them."""
    import pack_port

    if mc_versions.form(target) in (None, mc_versions.forms()[0]):
        return []
    try:
        files = pack_port.read(root)
        meta = json.loads(files["pack.mcmeta"].decode("utf-8-sig"))
        if meta.get("overlays", {}).get("entries"):                     # it has folders for versions, so it was thought of
            return []
        new, _ = pack_port.port(files, "data", target)
    except (pack_port.PortError, KeyError, ValueError, AttributeError, OSError):
        return []
    old = sorted(path for path, body in files.items() if path.startswith("data/") and new.get(path) != body)
    if not old:
        return []
    stops = [path for path in old if not ALONE.match(path)] if mc_versions.order(target) >= (26, 3) else [path for path in old if re.match(r"data/[^/]+/(?:dimension_type|timeline)/", path)]
    first = (stops or old)[0]
    return [{
        "code": "DP-005",
        "severity": "error",
        "path": first,
        "message": f"{len(old)} file{'s have' if len(old) > 1 else ' has'} the form of an older version. "
        + (f"A server of {target} refuses to start with this pack." if stops else f"A server of {target} starts, but what these files do no longer happens."),
        "remediation": "Let the kit translate the pack: pack_port.py all PACK makes one zip for every version from 1.21.11 on.",
    }]


def _extract_major(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, list) and value and isinstance(value[0], int) and not isinstance(value[0], bool):
        return value[0]
    return None


def audit_datapack_directory(
    datapack_dir: str | Path,
    *,
    target_mc_version: str = "1.21.4",
) -> dict[str, Any]:
    root = Path(datapack_dir).expanduser().resolve()
    if not root.is_dir():
        return {
            "ok": False,
            "grade": "F",
            "score": 0,
            "datapack_dir": str(root),
            "error": f"Datapack directory not found: {root}",
            "findings": [],
        }

    findings: list[dict[str, Any]] = []
    pack_mcmeta = root / "pack.mcmeta"
    pack_format: int | None = None
    expected_min = lowest_format(target_mc_version)

    if not pack_mcmeta.is_file():
        findings.append({
            "code": "DP-002",
            "severity": "error",
            "path": "pack.mcmeta",
            "message": "Missing pack.mcmeta at datapack root.",
            "remediation": f'Create pack.mcmeta with {{"pack": {{"pack_format": {expected_min}, "description": "..."}}}}.',
        })
    else:
        try:
            meta = json.loads(pack_mcmeta.read_text(encoding="utf-8"))
            pack_obj = meta.get("pack", {}) if isinstance(meta, dict) else {}
            pf = _extract_major(pack_obj.get("pack_format")) if isinstance(pack_obj, dict) else None
            max_fmt = _extract_major(pack_obj.get("max_format")) if isinstance(pack_obj, dict) else None
            min_fmt = _extract_major(pack_obj.get("min_format")) if isinstance(pack_obj, dict) else None
            effective_pf = pf if pf is not None else (max_fmt if max_fmt is not None else min_fmt)
            if effective_pf is not None:
                pack_format = effective_pf
                if effective_pf < expected_min:
                    findings.append({
                        "code": "DP-002",
                        "severity": "warning",
                        "path": "pack.mcmeta",
                        "message": f"pack_format={effective_pf} is older than Minecraft {target_mc_version} (expected >= {expected_min}).",
                        "remediation": f"Bump pack_format (or min_format/max_format) to {expected_min} and migrate singular folder names.",
                    })
            else:
                findings.append({
                    "code": "DP-002",
                    "severity": "error",
                    "path": "pack.mcmeta",
                    "message": "pack.mcmeta is missing integer pack.pack_format (or 26.x min_format/max_format).",
                    "remediation": f"Set pack.pack_format (or min_format/max_format) to {expected_min}.",
                })
        except (OSError, json.JSONDecodeError) as exc:
            findings.append({
                "code": "DP-002",
                "severity": "error",
                "path": "pack.mcmeta",
                "message": f"Invalid pack.mcmeta JSON: {exc}",
                "remediation": "Fix JSON syntax errors in pack.mcmeta.",
            })

    data_dir = root / "data"
    json_checked = 0
    mcfunction_checked = 0
    namespaces: list[str] = []

    if data_dir.is_dir():
        for ns_dir in sorted(p for p in data_dir.iterdir() if p.is_dir()):
            namespaces.append(ns_dir.name)
            for child in sorted(p for p in ns_dir.iterdir() if p.is_dir()):
                if child.name in PLURAL_TO_SINGULAR and (pack_format is None or pack_format >= 48 or expected_min >= 48):
                    singular = PLURAL_TO_SINGULAR[child.name]
                    findings.append({
                        "code": "DP-001",
                        "severity": "error",
                        "path": str(child.relative_to(root)),
                        "message": f"Deprecated 1.20 plural folder 'data/{ns_dir.name}/{child.name}/' is ignored in Minecraft 1.21+ (pack_format >= 48).",
                        "remediation": f"Rename directory to 'data/{ns_dir.name}/{singular}/'.",
                    })

        for jf in sorted(data_dir.rglob("*.json")):
            json_checked += 1
            try:
                json.loads(jf.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                findings.append({
                    "code": "DP-003",
                    "severity": "error",
                    "path": str(jf.relative_to(root)),
                    "message": f"Malformed JSON file: {exc}",
                    "remediation": "Validate and fix JSON syntax before loading datapack on Paper/Folia.",
                })

        for fn in sorted(data_dir.rglob("*.mcfunction")):
            mcfunction_checked += 1
            rel = str(fn.relative_to(root))
            try:
                text = fn.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for lineno, raw_line in enumerate(text.splitlines(), 1):
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                if re.search(r"@e(?:\s|$)", line):
                    findings.append({
                        "code": "DP-004",
                        "severity": "warning",
                        "path": f"{rel}:{lineno}",
                        "message": "Unfiltered '@e' entity selector scans every loaded entity across all dimensions (severe tick lag on tick.json).",
                        "remediation": "Restrict with type/tag/distance filters, e.g. @e[type=minecraft:marker,tag=mckit,distance=..32].",
                    })
                if re.search(r"\{[^}]*CustomModelData\s*:", line):
                    findings.append({
                        "code": "DP-004",
                        "severity": "warning",
                        "path": f"{rel}:{lineno}",
                        "message": "Legacy 1.20 NBT '{CustomModelData:...}' item syntax detected; Minecraft 1.21+ requires Data Components.",
                        "remediation": "Migrate to component syntax [minecraft:custom_model_data=...] or 1.21.4+ minecraft:item_model.",
                    })

    findings += old_forms(root, target_mc_version)
    penalty = sum(25 if f["severity"] == "error" else 10 for f in findings)
    score = max(0, min(100, 100 - penalty))
    grade = "A" if score >= 90 else "B" if score >= 78 else "C" if score >= 62 else "D" if score >= 45 else "F"

    return {
        "ok": not any(f["severity"] == "error" for f in findings),
        "grade": grade,
        "score": score,
        "datapack_dir": str(root),
        "target_mc_version": target_mc_version,
        "pack_format": pack_format,
        "namespaces": namespaces,
        "json_files_checked": json_checked,
        "mcfunction_files_checked": mcfunction_checked,
        "finding_count": len(findings),
        "findings": findings,
    }

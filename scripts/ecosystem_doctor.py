#!/usr/bin/env python3
"""Unified SalyVn MinecraftKit + 10-Tool Ecosystem Readiness Scorecard."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import qa_smoke_doctor
import toolchain_bridge


def _discover_skills(
    kit_root: Path,
    *,
    skill_search_dirs: list[Path] | None = None,
) -> tuple[int, list[str], dict[str, list[str]], dict[str, list[str]]]:
    """Scan installed agent skill directories and repo skill wrappers cleanly."""
    if skill_search_dirs is not None:
        candidates = [Path(p).expanduser() for p in skill_search_dirs]
    else:
        home = Path.home()
        candidates = [
            home / ".agents" / "skills",
            home / ".claude" / "skills",
            home / ".gemini" / "antigravity" / "skills",
            kit_root / "skills",
            kit_root / "skill-wrappers",
        ]

    discovered_paths: dict[str, list[str]] = {}
    locations: dict[str, list[str]] = {}
    seen_dirs: set[Path] = set()

    for scan_dir in candidates:
        try:
            resolved = scan_dir.resolve()
        except OSError:
            continue
        if resolved in seen_dirs or not resolved.is_dir():
            continue
        seen_dirs.add(resolved)

        found_here: list[str] = []
        for child in sorted(resolved.iterdir(), key=lambda p: p.name):
            if not child.is_dir() or child.name.startswith("."):
                continue
            if (child / "SKILL.md").is_file() or resolved.name in ("skills", "skill-wrappers"):
                found_here.append(child.name)
                discovered_paths.setdefault(child.name, []).append(str(child))
        if found_here:
            locations[str(resolved)] = found_here

    if skill_search_dirs is None and (kit_root / "SKILL.md").is_file():
        root_skill_name = "minecraftkit"
        root_str = str(kit_root.resolve())
        if root_skill_name not in discovered_paths:
            discovered_paths[root_skill_name] = [root_str]
        elif root_str not in discovered_paths[root_skill_name]:
            discovered_paths[root_skill_name].append(root_str)

    skill_names = sorted(discovered_paths)
    return len(skill_names), skill_names, locations, discovered_paths


def run_full_ecosystem_doctor(
    kit_root: Path,
    *,
    skill_search_dirs: list[Path] | None = None,
) -> dict[str, Any]:
    local_doc = qa_smoke_doctor.run_kit_doctor(kit_root)
    tools_list = list(getattr(toolchain_bridge, "SUITE_TOOLS", ()))

    installed_suite = 0
    suite_status: list[dict[str, Any]] = []
    for entry in tools_list:
        if not isinstance(entry, dict):
            continue
        tid = str(entry.get("id", ""))
        bin_names = entry.get("binary_names") or [tid]
        binary = str(bin_names[0])
        found_path = ""
        for cand in bin_names:
            hit = shutil.which(str(cand))
            if hit:
                found_path = hit
                break
        if found_path:
            installed_suite += 1
        suite_status.append({
            "id": tid,
            "repo": entry.get("repo", f"SalyyS1/{tid}"),
            "category": entry.get("category", "toolchain"),
            "binary": binary,
            "installed_locally": bool(found_path),
            "path": found_path,
        })

    skill_count, skills_discovered, skill_locations, skill_paths = _discover_skills(
        kit_root,
        skill_search_dirs=skill_search_dirs,
    )
    bridge_ready = (kit_root / "bridge-plugin" / "src" / "main" / "java" / "com" / "salyvn" / "mckit" / "bridge" / "McKitBridgePlugin.java").is_file()
    mod_ready = (kit_root / "client-mod" / "src" / "main" / "java" / "com" / "salyvn" / "mckit" / "client" / "McKitVisualClientMod.java").is_file()
    docker_ready = (kit_root / "docker" / "docker-compose.testgrid.yml").is_file()

    kit_version = local_doc.get("kit_version") or qa_smoke_doctor.detect_kit_version(kit_root)

    return {
        "ok": bool(local_doc.get("ok", True)),
        "kit_version": kit_version,
        "local_runtime_grade": local_doc.get("grade", "A"),
        "local_runtime_score": local_doc.get("score", 100),
        "skill_count": skill_count,
        "skills_discovered": skills_discovered,
        "skill_locations": skill_locations,
        "skill_paths": skill_paths,
        "companion_components": {
            "bridge_plugin_ready": bridge_ready,
            "fabric_client_mod_ready": mod_ready,
            "docker_testgrid_ready": docker_ready,
        },
        "suite_tool_count": len(suite_status),
        "suite_installed_count": installed_suite,
        "suite_tools": suite_status,
        "runtimes": local_doc.get("checks", []),
    }

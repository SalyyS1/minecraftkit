"""Validate the structure and catalogs of MCKit, in a repository checkout or in an installed copy."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

from build_manifest import (
    INSTALL_TARGETS,
    KIT_NAME,
    KIT_VERSION,
    RESEARCH_DATE,
    SCHEMA_VERSION,
    TRACKED,
    build as build_release_manifest,
)
import api_index
from validate_minecraftkit_catalogs import validate_minecraftkit
from ecosystem_api_catalog import validate_catalog as validate_ecosystem_catalog


# Files that every installed copy needs.
REQUIRED = (
    "LICENSE",
    "LICENSE-ASSETS",
    "NOTICE.md",
    "README.md",
    "SKILL.md",
    "agents/openai.yaml",
    "commands/mc.md",
    "commands/mc/bot.md",
    "commands/mc/build.md",
    "commands/mc/client.md",
    "commands/mc/core.md",
    "commands/mc/dialog.md",
    "commands/mc/map.md",
    "commands/mc/model.md",
    "commands/mc/mythic.md",
    "commands/mc/nms.md",
    "commands/mc/ops.md",
    "commands/mc/pack.md",
    "commands/mc/protocol.md",
    "commands/mc/qa.md",
    "commands/mc/rpg.md",
    "commands/mc/shader.md",
    "commands/mc/suite.md",
    "data/api-coverage.json",
    "data/api-index.json",
    "data/block-colors.json",
    "data/block-states-1.21.11.json",
    "data/core-shader-kit/default-font-widths.json",
    "data/dialog-examples/crypt.json",
    "data/dialog-examples/station.json",
    "data/dialog-examples/teahouse.json",
    "data/github-source-catalog.json",
    "data/github-source-snapshot.json",
    "data/minecraft-domain-catalog.json",
    "data/minecraft-release-capabilities.json",
    "data/minecraft-version-catalog.json",
    "data/model-craft-priors.json",
    "data/mythic-reference.json",
    "data/pack-example-desert-pirate.json",
    "data/plugin-insights.json",
    "docs/aseprite-resource-pack-pipeline.md",
    "docs/custom-content-deploy.md",
    "docs/index.md",
    "docs/minecraft-ecosystem-api-atlas.md",
    "docs/original-addon-blueprints.md",
    "docs/plugin-architecture-and-logic.md",
    "docs/plugin-engineering-handbook.md",
    "docs/professional-engineering-patterns.md",
    "docs/rpg-feature-catalog.md",
    "manifest.json",
    "references/addon-blueprint.md",
    "references/ai-test-client.md",
    "references/api-lookup.md",
    "references/architecture-review.md",
    "references/autonomous-bot-qa.md",
    "references/boss-craft.md",
    "references/client-and-projection.md",
    "references/client-compatibility.md",
    "references/compatibility-and-safety.md",
    "references/core-platforms-and-versions.md",
    "references/core-shader-effects.md",
    "references/cutscenes.md",
    "references/database-config-and-runtime.md",
    "references/dialog-skins.md",
    "references/dialogs-and-client-actions.md",
    "references/end-to-end-qa-pipeline.md",
    "references/gui-hud-and-vfx.md",
    "references/hosting-vps-sftp-ops.md",
    "references/kotlin-java-gradle.md",
    "references/living-sky.md",
    "references/survival-land.md",
    "references/map-building.md",
    "references/map-detailing.md",
    "references/map-types.md",
    "references/minigames.md",
    "references/minimap-waypoints-wardrobe.md",
    "references/model-craft-playbook.md",
    "references/models-and-animation.md",
    "references/moving-between-versions.md",
    "references/mythic-suite.md",
    "references/naming.md",
    "references/nms-and-mappings.md",
    "references/packets-and-protocols.md",
    "references/player-with-a-mind.md",
    "references/plugin-build-and-shipping.md",
    "references/plugin-routing-index.md",
    "references/project-workflow.md",
    "references/release-publishing-checklist.md",
    "references/resource-and-data-packs.md",
    "references/rpg-feature-design.md",
    "references/server-from-zero.md",
    "references/shaders-and-rendering.md",
    "references/source-analysis-and-regeneration.md",
    "references/unified-salyvn-toolchain.md",
    "references/upstream-source-catalog.md",
    "references/weapons-in-hand-and-crates.md",
    "references/which-server.md",
    "references/wild-structures.md",
    "scripts/ai_client.py",
    "scripts/api_index.py",
    "scripts/bbmodel_writer.py",
    "scripts/bot_pool_env.py",
    "scripts/build_site.py",
    "scripts/clip_pack.py",
    "scripts/test_player.py",
    "scripts/plain_java.py",
    "scripts/player.py",
    "scripts/player_body.py",
    "scripts/player_detect.py",
    "scripts/player_engine.py",
    "scripts/player_exam.py",
    "scripts/player_mcp.py",
    "scripts/player_minecraft.py",
    "scripts/player_needs.py",
    "scripts/player_report.py",
    "scripts/player_witness.py",
    "scripts/player_wordless.py",
    "scripts/sound_check.py",
    "data/sound-names-1.21.11.json",
    "scripts/core_shader_gl.py",
    "scripts/core_shader_kit.py",
    "scripts/crate_kit.py",
    "scripts/cutscene_kit.py",
    "scripts/cutscene_preview.py",
    "scripts/dialog_kit.py",
    "scripts/dialog_render.py",
    "scripts/dialog_styles.py",
    "scripts/dialog_validator.py",
    "scripts/effect_sheets.py",
    "scripts/export_tools.py",
    "scripts/hands_kit.py",
    "scripts/hud_map.py",
    "scripts/install-from-github.ps1",
    "scripts/install-global.ps1",
    "scripts/live_bot.py",
    "scripts/map_builder.py",
    "scripts/map_carve.py",
    "scripts/map_details.py",
    "scripts/map_plan.py",
    "scripts/map_lively.py",
    "scripts/map_preview.py",
    "scripts/map_render.py",
    "scripts/map_scenes.py",
    "scripts/map_shots.py",
    "scripts/mc_versions.py",
    "scripts/mckit.py",
    "scripts/mckit_build.py",
    "scripts/mckit_check.py",
    "scripts/mckit_deploy.py",
    "scripts/mckit_figures.py",
    "scripts/mckit_finished.py",
    "scripts/mckit_history.py",
    "scripts/mckit_land.py",
    "scripts/mckit_look.py",
    "scripts/mckit_pages.py",
    "scripts/mckit_places.py",
    "scripts/mckit_presets.py",
    "scripts/mckit_map_starter.py",
    "scripts/mckit_prepare.py",
    "scripts/mckit_project.py",
    "scripts/mckit_quests.py",
    "scripts/mckit_scene.py",
    "scripts/mckit_sense.py",
    "scripts/mckit_ship.py",
    "scripts/mckit_starter.py",
    "scripts/mckit_themes.py",
    "scripts/mckit_try.py",
    "scripts/mckit_version.py",
    "scripts/mckit_visit.py",
    "scripts/mckit_wish.py",
    "scripts/model_craft_check.py",
    "scripts/model_kit.py",
    "scripts/model_motion.py",
    "scripts/model_shots.py",
    "scripts/mythic_kit.py",
    "scripts/names_kit.py",
    "scripts/official_server.py",
    "scripts/pack_armour.py",
    "scripts/pack_art.py",
    "scripts/pack_check.py",
    "scripts/pack_frames.py",
    "scripts/pack_icons.py",
    "scripts/pack_items.py",
    "scripts/pack_kit.py",
    "scripts/pack_port.py",
    "scripts/pack_screens.py",
    "scripts/pack_skin.py",
    "scripts/pack_vfx.py",
    "scripts/pack_weapons.py",
    "scripts/pixel_font.py",
    "scripts/pixel_lint.py",
    "scripts/portrait_kit.py",
    "scripts/server_arrival.py",
    "scripts/server_kinds.py",
    "scripts/server_lag.py",
    "scripts/server_setup.py",
    "scripts/server_upgrade.py",
    "scripts/server_visit.py",
    "scripts/shader_port.py",
    "scripts/site_markdown.py",
    "scripts/sky_art.py",
    "scripts/sky_kit.py",
    "scripts/sky_moods.py",
    "scripts/structure_kit.py",
    "scripts/tool_contract.py",
    "scripts/tool_finder.py",
    "scripts/tool_gateway.py",
    "scripts/tool_groups.py",
    "scripts/tool_smoke.py",
    "scripts/victim.py",
    "scripts/wardrobe_kit.py",
    "scripts/world_folders.py",
    "skill-wrappers/mc-bot/SKILL.md",
    "skill-wrappers/mc-build/SKILL.md",
    "skill-wrappers/mc-client/SKILL.md",
    "skill-wrappers/mc-core/SKILL.md",
    "skill-wrappers/mc-dialog/SKILL.md",
    "skill-wrappers/mc-map/SKILL.md",
    "skill-wrappers/mc-model/SKILL.md",
    "skill-wrappers/mc-mythic/SKILL.md",
    "skill-wrappers/mc-nms/SKILL.md",
    "skill-wrappers/mc-ops/SKILL.md",
    "skill-wrappers/mc-pack/SKILL.md",
    "skill-wrappers/mc-protocol/SKILL.md",
    "skill-wrappers/mc-qa/SKILL.md",
    "skill-wrappers/mc-rpg/SKILL.md",
    "skill-wrappers/mc-shader/SKILL.md",
    "skill-wrappers/mc-suite/SKILL.md",
)
# Files that only a checkout has: the installers and the release archive leave them out.
REPOSITORY_REQUIRED = (
    "data/server-setup.json",
    "data/source-inventory.json",
    "docs/maintainers/agentkit-skill-design.md",
    "docs/maintainers/codex-claude-compatibility.md",
    "docs/maintainers/research-methodology.md",
    "tests/evals.json",
    "tests/test_core_shader_kit.py",
    "tests/test_dialog_kit.py",
    "tests/test_dialog_validator.py",
    "tests/test_export_tools.py",
    "tests/test_github_bootstrap_installer.py",
    "tests/test_honest_results.py",
    "tests/test_install_layout.py",
    "tests/test_install_payload.py",
    "tests/test_map_builder.py",
    "tests/test_map_carve.py",
    "tests/test_map_details.py",
    "tests/test_mckit_deploy.py",
    "tests/test_mckit_project.py",
    "tests/test_mckit_gates.py",
    "tests/test_mckit_land.py",
    "tests/test_mckit_finished.py",
    "tests/test_model_craft_check.py",
    "tests/test_pack_check.py",
    "tests/test_pack_kit.py",
    "tests/test_season_qa.py",
    "tests/test_season_server_kit.py",
    "tests/test_server_setup.py",
    "tests/test_site.py",
    "tests/test_tool_contract.py",
    "tests/test_tool_gateway.py",
    "tests/test_tool_groups.py",
    "tests/test_tool_smoke.py",
)

ALLOWED_TOP_LEVEL_FILES = {"SKILL.md", "README.md", "README.vi.md", "NOTICE.md", "LICENSE", "LICENSE-ASSETS", "manifest.json"}
ALLOWED_DIRECTORY_EXTENSIONS = {
    "agents": {".yaml"},
    "assets": set(),
    "commands": {".md"},
    "data": {".json", ".glsl", ".vsh", ".fsh", ".png"},  # shader modules and drawn sheets of core_shader_kit
    "docs": {".md"},
    "references": {".md"},
    "scripts": {".py", ".ps1", ".js"},  # viewer.js draws models for the pictures an assistant looks at
    "skill-wrappers": {".md"},
}
# File and folder names that are never installed, at any depth. npm/lib/posix-installer.js and
# scripts/install-global.ps1 keep the same list; tests/test_install_payload.py compares them.
EXCLUDED_DIRECTORY_NAMES = {
    "dist", "npm", "bot", "bridge-plugin", "client-mod", "docker", "site", "showcase", "tests", "maintainers", "source-inventory.json",
    "rbxkit",                                                           # the second kit of this repository: own folder, own package, own checks
    "node_modules", "__pycache__", ".pytest_cache",
    ".git", ".github", ".gitignore", ".gitattributes",
    "Dockerfile", "glama.json", "smithery.yaml", "server.json",
}
EXCLUDED_DIRECTORY_PREFIXES = (".api-stage-", ".web-stage-", ".minecraft-rpg-kit-stage-", ".minecraftkit-stage-", ".minecraftkit-commands-stage-")
FORBIDDEN_SOURCE_EXTENSIONS = {".class", ".dex", ".groovy", ".jar", ".java", ".kt", ".kts", ".scala"}
FORBIDDEN_SOURCE_DIRECTORIES = {"decomp", "decompiled", "decompiled-source", "decompiled-sources"}
RELEASE_TOP_LEVEL_KEYS = {
    "schema_version", "name", "version", "research_date", "catalog", "plugins", "artifacts", "install_targets",
}


def strict_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=lambda value: (_ for _ in ()).throw(ValueError(f"Non-standard JSON constant {value} in {path}")))


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def safe_posix_descendant(root: Path, relative: str) -> Path:
    """Resolve a normalized POSIX-relative path and prove it stays under root."""
    if not isinstance(relative, str) or not relative or "\\" in relative or "\0" in relative:
        raise ValueError(f"unsafe relative path: {relative!r}")
    pure = PurePosixPath(relative)
    if pure.is_absolute() or pure.as_posix() != relative or any(part in {"", ".", ".."} or ":" in part for part in pure.parts):
        raise ValueError(f"unsafe relative path: {relative!r}")
    resolved_root = root.resolve()
    candidate = (resolved_root / Path(*pure.parts)).resolve()
    try:
        candidate.relative_to(resolved_root)
    except ValueError as error:
        raise ValueError(f"path escapes release root: {relative!r}") from error
    return candidate


def _is_excluded(relative: Path) -> bool:
    return any(
        part in EXCLUDED_DIRECTORY_NAMES or any(part.startswith(prefix) for prefix in EXCLUDED_DIRECTORY_PREFIXES)
        for part in relative.parts
    )


def release_payload_files(root: Path) -> list[Path]:
    """Return the explicit, copyright-safe release payload or raise ValueError."""
    root = root.resolve()
    for child in root.iterdir():
        relative = Path(child.name)
        if child.is_symlink() or getattr(child.lstat(), "st_file_attributes", 0) & 0x400:
            raise ValueError(f"reparse point is not allowed: {child.name}")
        if _is_excluded(relative):
            continue
        if child.is_file() and child.name not in ALLOWED_TOP_LEVEL_FILES:
            raise ValueError(f"unexpected top-level file: {child.name}")
        if child.is_dir() and child.name not in ALLOWED_DIRECTORY_EXTENSIONS:
            raise ValueError(f"unexpected top-level directory: {child.name}")
        if not child.is_file() and not child.is_dir():
            raise ValueError(f"unsupported top-level entry: {child.name}")

    files: list[Path] = []
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if _is_excluded(relative):
            continue
        if path.is_symlink() or getattr(path.lstat(), "st_file_attributes", 0) & 0x400:
            raise ValueError(f"reparse point is not allowed: {relative.as_posix()}")
        if any(part.lower() in FORBIDDEN_SOURCE_DIRECTORIES for part in relative.parts):
            raise ValueError(f"decompiled-source directory is not allowed: {relative.as_posix()}")
        if not path.is_file():
            continue
        lower_name = path.name.lower()
        suffix = path.suffix.lower()
        if suffix in FORBIDDEN_SOURCE_EXTENSIONS or lower_name == ".env" or lower_name.startswith(".env."):
            raise ValueError(f"forbidden release payload: {relative.as_posix()}")
        top_level = relative.parts[0]
        if len(relative.parts) == 1:
            if path.name not in ALLOWED_TOP_LEVEL_FILES:
                raise ValueError(f"unexpected top-level file: {relative.as_posix()}")
        elif suffix not in ALLOWED_DIRECTORY_EXTENSIONS.get(top_level, set()):
            raise ValueError(f"unsupported file type in {top_level}: {relative.as_posix()}")
        files.append(path)
    return sorted(files, key=lambda path: path.relative_to(root).as_posix())


def frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        raise ValueError("SKILL.md must start with YAML frontmatter")
    block = text[4:text.index("\n---\n", 4)]
    result = {}
    for line in block.splitlines():
        if ":" not in line:
            raise ValueError(f"Invalid frontmatter line: {line}")
        key, value = line.split(":", 1)
        result[key.strip()] = value.strip().strip('"\'')
    return result


def strictly_equal(actual: Any, expected: Any) -> bool:
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return set(actual) == set(expected) and all(strictly_equal(actual[key], value) for key, value in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(strictly_equal(left, right) for left, right in zip(actual, expected))
    return actual == expected


def validate_release_manifest(root: Path, release: Any, expected: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(release, dict):
        return ["release manifest must be a JSON object"]
    if set(release) != RELEASE_TOP_LEVEL_KEYS:
        errors.append("release manifest top-level keys are invalid")
    scalar_expectations = {
        "schema_version": SCHEMA_VERSION,
        "name": KIT_NAME,
        "version": KIT_VERSION,
        "research_date": RESEARCH_DATE,
    }
    for key, value in scalar_expectations.items():
        if type(release.get(key)) is not type(value) or release.get(key) != value:
            errors.append(f"release manifest {key} is invalid")
    if not strictly_equal(release.get("catalog"), expected["catalog"]):
        errors.append("release manifest catalog is invalid")
    if not strictly_equal(release.get("plugins"), expected["plugins"]):
        errors.append("release manifest plugins are invalid")
    if not strictly_equal(release.get("install_targets"), INSTALL_TARGETS):
        errors.append("release manifest install targets are invalid")

    artifacts = release.get("artifacts")
    if not isinstance(artifacts, dict):
        errors.append("release manifest artifacts must be an object")
        return errors
    if set(artifacts) != set(TRACKED):
        errors.append("release manifest artifact set is invalid")
    for relative, descriptor in artifacts.items():
        try:
            path = safe_posix_descendant(root, relative)
        except ValueError as error:
            errors.append(f"release artifact path is invalid: {error}")
            continue
        if not isinstance(descriptor, dict) or set(descriptor) != {"bytes", "sha256"}:
            errors.append(f"release artifact descriptor is invalid: {relative}")
            continue
        byte_count = descriptor.get("bytes")
        checksum = descriptor.get("sha256")
        if type(byte_count) is not int or byte_count < 0 or not isinstance(checksum, str) or re.fullmatch(r"[0-9a-f]{64}", checksum) is None:
            errors.append(f"release artifact descriptor is invalid: {relative}")
            continue
        expected_descriptor = expected["artifacts"].get(relative)
        if expected_descriptor is None or not strictly_equal(descriptor, expected_descriptor) or not path.is_file():
            errors.append(f"release artifact hash mismatch: {relative}")
    return errors


def validate(root: Path) -> list[str]:
    errors: list[str] = []
    in_repository = (root / "tests").is_dir()
    for relative in REQUIRED + (REPOSITORY_REQUIRED if in_repository else ()):
        if not (root / relative).is_file():
            errors.append(f"missing required file: {relative}")
    if errors:
        return errors

    try:
        release_payload_files(root)
    except (OSError, ValueError) as error:
        errors.append(f"release tree is invalid: {error}")

    skill_text = (root / "SKILL.md").read_text(encoding="utf-8")
    try:
        metadata = frontmatter(skill_text)
        if set(metadata) != {"name", "description"}:
            errors.append("SKILL.md frontmatter must contain only name and description")
        if metadata.get("name") != root.name.lower() and root.name.lower() != "minecraftrpgkit":
            errors.append("skill folder/name mismatch")
        if metadata.get("name") != "minecraftkit":
            errors.append("skill name must be minecraftkit")
        if not 1 <= len(metadata.get("description", "")) <= 1024:
            errors.append("skill description length must be 1..1024")
    except ValueError as error:
        errors.append(str(error))
    if len(skill_text.splitlines()) > 300:
        errors.append("SKILL.md exceeds 300 lines")
    if re.search(r"\bTODO\b|\[TODO", skill_text, re.IGNORECASE):
        errors.append("SKILL.md contains a placeholder")
    for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", skill_text):
        if "://" not in target and not (root / target.split("#", 1)[0]).is_file():
            errors.append(f"broken SKILL.md link: {target}")

    try:
        api = api_index.expand(strict_json(root / "data/api-index.json"))
        coverage_doc = strict_json(root / "data/api-coverage.json")
        source = strict_json(root / "data/source-inventory.json") if in_repository else None
        insights = strict_json(root / "data/plugin-insights.json")
        release = strict_json(root / "manifest.json")
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as error:
        return errors + [f"JSON validation failed: {error}"]

    named_documents = {
        "api-index.json": api,
        "api-coverage.json": coverage_doc,
        "plugin-insights.json": insights,
    }
    invalid_documents = [name for name, document in named_documents.items() if not isinstance(document, dict)]
    if invalid_documents:
        return errors + [f"JSON schema invalid; expected objects: {', '.join(invalid_documents)}"]

    try:
        plugins = api["plugins"]
        coverage = coverage_doc["plugins"]
        if not isinstance(plugins, list) or not isinstance(coverage, list):
            raise TypeError("API and coverage plugins must be arrays")
        insight_plugins = insights["plugins"]
        if not isinstance(insight_plugins, list):
            raise TypeError("plugin insights must be an array")
        if not all(isinstance(item, dict) for item in coverage + plugins + insight_plugins):
            raise TypeError("catalog array entries must be objects")
        if len(plugins) != 10 or len(coverage) != 10:
            errors.append("API and coverage must each contain 10 plugins")
        if coverage_doc.get("unexplained_errors") != 0 or any(not isinstance(item.get("parse_errors"), list) or item["parse_errors"] for item in coverage):
            errors.append("API coverage contains parser errors")
        ids: list[str] = []
        all_types = all_members = owned_types = owned_members = 0
        for plugin in plugins:
            classes = plugin["classes"]
            if not isinstance(classes, list):
                raise TypeError("API classes must be arrays")
            all_types += len(classes)
            for record in classes:
                if not isinstance(record, dict):
                    raise TypeError("API class entries must be objects")
                ids.append(record["id"])
                members = record["members"]
                if not isinstance(members, list) or not all(isinstance(member, dict) for member in members):
                    raise TypeError("API members must be arrays of objects")
                all_members += len(members)
                if record.get("origin", "plugin-owned") == "plugin-owned":
                    owned_types += 1
                    owned_members += len(members)
                ids.extend(member["id"] for member in members)
        duplicates = [value for value, count in Counter(ids).items() if count > 1]
        if duplicates:
            errors.append(f"duplicate API IDs: {len(duplicates)}")
        if (all_types, all_members, owned_types, owned_members) != (5345, 41887, 4947, 39262):
            errors.append(f"catalog counts changed: {(all_types, all_members, owned_types, owned_members)}")
        if {item["name"] for item in plugins} != {item["plugin"] for item in coverage}:
            errors.append("API and coverage plugin names differ")
        if len(insight_plugins) != 10:
            errors.append("curated plugin coverage is incomplete")
        if source is not None and (source.get("jar_count") != 10 or source.get("decompiled_root_count") != 10 or source.get("decompiled_file_count") != 11490):
            errors.append("source inventory counts are incomplete")
    except (AttributeError, IndexError, KeyError, TypeError) as error:
        return errors + [f"catalog schema invalid: {type(error).__name__}: {error}"]

    for path in (root / "docs").rglob("*.md"):
        if len(path.read_text(encoding="utf-8").splitlines()) > 800:
            errors.append(f"documentation exceeds 800 lines: {path.relative_to(root)}")

    errors.extend(validate_minecraftkit(root))
    errors.extend(validate_ecosystem_catalog(root))

    try:
        expected_release = build_release_manifest(root)
        errors.extend(validate_release_manifest(root, release, expected_release))
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError) as error:
        errors.append(f"release manifest inputs are invalid: {type(error).__name__}: {error}")

    for path in (root / "scripts").glob("*.py"):
        try:
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as error:
            errors.append(f"Python syntax error in {path.name}: {error}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root.resolve()
    errors = validate(root)
    if errors:
        print(f"MCKit validation: FAIL ({len(errors)} issues)")
        for error in errors:
            print(f"- {error}")
        return 1
    print("MCKit validation: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""MCP tool definitions and handlers for Fabric / NeoForge mod development.

Kept in its own module so mcp_server.py only needs a one-line registration hook.
Handlers return plain dicts; mcp_server wraps them into ToolOutcome.
"""

from __future__ import annotations

from typing import Any, Callable

import mod_jar_inspector
import mod_project_scaffold
import mod_toolchain_versions

LOADER_PROP = {"type": "string", "enum": ["fabric", "neoforge"], "description": "Mod loader."}
MC_PROP = {"type": "string", "description": "Minecraft version id, e.g. '26.3', '26.1.2', '1.21.11', '1.21.1'."}
MAPPINGS_PROP = {
    "type": "string",
    "enum": ["auto", "mojmap", "yarn", "parchment", "none"],
    "description": (
        "Mappings for obfuscated (<=1.21.11) targets. auto = Mojang names for Fabric, Mojang+Parchment for NeoForge. "
        "26.1+ is unobfuscated and only accepts auto/none."
    ),
}
OFFLINE_PROP = {
    "type": "boolean",
    "description": "Skip network lookups and use the pinned 2026-12-03 snapshot (default false: fetch live).",
}

TOOL_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "name": "mc_mod_resolve_toolchain",
        "title": "Resolve Current Fabric / NeoForge Mod Toolchain Versions",
        "description": (
            "Resolve the versions a Fabric or NeoForge mod needs for a Minecraft release: Java (Mojang piston-meta), "
            "Fabric Loader, Loom plugin id and version, Fabric API, Yarn availability, NeoForge build, ModDevGradle, "
            "Parchment and the Gradle wrapper used by the official template. Fetched live from meta.fabricmc.net, "
            "maven.fabricmc.net, maven.neoforged.net and Mojang, with a dated pinned fallback; every value reports "
            "its source URL and whether it was live or pinned."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"loader": LOADER_PROP, "mc_version": MC_PROP, "mappings": MAPPINGS_PROP, "offline": OFFLINE_PROP},
            "required": ["loader", "mc_version"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "mc_mod_generate_scaffold",
        "title": "Generate a Fabric / NeoForge Mod Project Scaffold",
        "description": (
            "Generate a minimal mod project modelled on the official FabricMC example mod or NeoForge MDK "
            "(ModDevGradle): settings/build.gradle, gradle.properties, wrapper properties, fabric.mod.json or "
            "neoforge.mods.toml, common + client entrypoints, optional mixin configs and a CI workflow. Unobfuscated "
            "26.1+ targets use the non-remapping Loom plugin and plain implementation dependencies. Returns file "
            "contents, or writes them when output_dir is given (refuses to overwrite unless overwrite=true). The "
            "binary Gradle wrapper jar is not generated."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "loader": LOADER_PROP,
                "mc_version": MC_PROP,
                "mod_id": {"type": "string", "description": "Mod id (Fabric: ^[a-z][a-z0-9_-]{1,63}$, NeoForge: ^[a-z][a-z0-9_]{1,63}$)."},
                "package": {"type": "string", "description": "Java base package (default com.example.<mod_id>)."},
                "mod_name": {"type": "string"},
                "mod_version": {"type": "string", "default": "1.0.0"},
                "license": {"type": "string", "default": "All-Rights-Reserved"},
                "author": {"type": "string"},
                "mappings": MAPPINGS_PROP,
                "include_mixins": {"type": "boolean", "default": True},
                "output_dir": {"type": "string", "description": "Optional directory to write the project into."},
                "overwrite": {"type": "boolean", "default": False},
                "offline": OFFLINE_PROP,
            },
            "required": ["loader", "mc_version", "mod_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": True},
    },
    {
        "name": "mc_mod_inspect_jar",
        "title": "Inspect a Built Mod Jar (Metadata, Mixins, Side Safety, Java Level)",
        "description": (
            "Statically inspect a Fabric, NeoForge or Forge mod jar: validate fabric.mod.json / neoforge.mods.toml "
            "against the published specs, check referenced entrypoints, mixin configs, class tweakers, access "
            "transformers and nested jars exist, flag mixin classes referenced directly by ordinary code, common "
            "mixins targeting client classes, classes reachable from common entrypoints that reference "
            "net.minecraft.client / com.mojang.blaze3d, and bytecode newer than the Minecraft version's Java. With "
            "minecraft_jar (26.1+), also verifies @Mixin targets and injector method names exist."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "jar_path": {"type": "string", "description": "Path to the mod jar."},
                "minecraft_jar": {"type": "string", "description": "Optional Minecraft client or server jar for target checks."},
                "max_findings": {"type": "integer", "minimum": 1, "maximum": 500, "default": 100},
            },
            "required": ["jar_path"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
)


def _bool(args: dict[str, Any], key: str, default: bool) -> bool:
    value = args.get(key, default)
    if not isinstance(value, bool):
        raise ValueError(f"'{key}' must be a boolean.")
    return value


def _resolver(args: dict[str, Any]) -> mod_toolchain_versions.ToolchainResolver:
    return mod_toolchain_versions.ToolchainResolver(offline=_bool(args, "offline", False))


def resolve_toolchain(args: dict[str, Any]) -> dict[str, Any]:
    mappings = args.get("mappings", "auto")
    if not isinstance(mappings, str):
        raise ValueError("'mappings' must be a string.")
    return mod_toolchain_versions.resolve_toolchain(
        str(args.get("loader", "")), args.get("mc_version"), mappings=mappings, resolver=_resolver(args)
    )


def generate_scaffold(args: dict[str, Any]) -> dict[str, Any]:
    scaffold_args = {k: v for k, v in args.items() if k not in {"output_dir", "overwrite", "offline"}}
    result = mod_project_scaffold.generate_scaffold(scaffold_args, resolver=_resolver(args))
    output_dir = args.get("output_dir")
    if output_dir is not None:
        if not isinstance(output_dir, str) or not output_dir.strip():
            raise ValueError("'output_dir' must be a non-empty string.")
        written = mod_project_scaffold.write_scaffold(output_dir, result["files"], overwrite=_bool(args, "overwrite", False))
        return {"toolchain": result["toolchain"], "written": written, "next_steps": result["next_steps"]}
    return result


def inspect_jar(args: dict[str, Any]) -> dict[str, Any]:
    jar_path = args.get("jar_path")
    if not isinstance(jar_path, str) or not jar_path.strip():
        raise ValueError("'jar_path' must be a non-empty string.")
    minecraft_jar = args.get("minecraft_jar")
    if minecraft_jar is not None and (not isinstance(minecraft_jar, str) or not minecraft_jar.strip()):
        raise ValueError("'minecraft_jar' must be a non-empty string when given.")
    max_findings = args.get("max_findings", 100)
    if isinstance(max_findings, bool) or not isinstance(max_findings, int) or not 1 <= max_findings <= 500:
        raise ValueError("'max_findings' must be an integer between 1 and 500.")
    report = mod_jar_inspector.inspect_mod_jar(jar_path, minecraft_jar=minecraft_jar)
    total = len(report["findings"])
    if total > max_findings:
        report["findings"] = report["findings"][:max_findings]
        report["truncated_findings"] = total - max_findings
    return report


HANDLERS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "mc_mod_resolve_toolchain": resolve_toolchain,
    "mc_mod_generate_scaffold": generate_scaffold,
    "mc_mod_inspect_jar": inspect_jar,
}


def mcp_handlers(outcome_type: Callable[..., Any], render: Callable[[Any], str]) -> dict[str, Callable[[dict[str, Any]], Any]]:
    """Wrap HANDLERS for mcp_server: ``outcome_type(text)``; render = JSON pretty printer.

    Invalid input raises, and mcp_server turns the exception into an isError result. A jar
    that fails inspection is still a successful tool call; the verdict is in the payload.
    """

    def wrap(handler: Callable[[dict[str, Any]], dict[str, Any]]) -> Callable[[dict[str, Any]], Any]:
        def call(args: dict[str, Any]) -> Any:
            return outcome_type(render(handler(args)))

        return call

    return {name: wrap(handler) for name, handler in HANDLERS.items()}

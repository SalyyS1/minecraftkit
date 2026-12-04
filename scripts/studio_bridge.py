"""Turnkey MCP tool bridge for vendored OmniFactory studio, devtest, world, ops, and publish engines.

Exposes 13 self-validating MCP tools matching the MinecraftKit plugin bridge contract:
  - TOOL_DEFINITIONS: list[dict[str, Any]]
  - TOOL_NAMES: tuple[str, ...]
  - call_tool(tool_name: str, args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]

All optional third-party libraries (numpy, PIL, pyyaml, nbtlib, lz4) are imported lazily
inside tool execution via ``studio_engines.load_engine`` so MCP server startup has zero
hard dependency overhead.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from studio_engines import load_engine, resolve_engine_dir

ASSETS_3D_ENUM: tuple[str, ...] = (
    "abyssal_sovereign_boss",
    "infernal_elder_dragon",
    "crystal_colossus_boss",
    "soul_reaper_wraith",
    "solaris_greatsword_3d",
    "solaris_battleaxe_3d",
    "solaris_astral_scythe_3d",
    "solaris_runed_pickaxe_3d",
    "arcanist_spell_table",
    "mimic_treasure_chest",
    "royal_dragon_throne",
    "starlight_berry_crop",
    "abyssal_lanternfish_fishing",
    "nine_tail_kitsune_pet",
    "runebound_war_stag_mount",
    "valkyrie_seraph_wings",
    "wayfarer_adventurer_backpack",
)

UI_PACK_ENUM: tuple[str, ...] = (
    "ornate_forge_chest_gui",
    "mmorpg_bossbar_skill_hud",
    "pixel_rank_badges_pack",
)

SPRITE_ARCHETYPES_ENUM: tuple[str, ...] = (
    "armor",
    "axe",
    "badge",
    "boss",
    "boss_icon",
    "chestplate",
    "crate_icon",
    "gem",
    "key",
    "pickaxe",
    "scythe",
    "shard",
    "shield",
    "staff",
    "sword",
    "totem",
    "wand",
)

SPRITE_THEMES_ENUM: tuple[str, ...] = (
    "volcanic_obsidian",
    "celestial_diamond",
    "emerald_warden",
    "solar_gold",
    "amethyst_void",
    "frost_steel",
)

VOXEL_ASSETS_ENUM: tuple[str, ...] = (
    "shrine_kitsune_mask_3dpixel",
    "snow_bunny_plushie_3dpixel",
    "jade_dragon_totem_3dpixel",
    "celestial_moon_blade_3dpixel",
    "royal_crown_halo_3dpixel",
    "arcane_lantern_staff_3dpixel",
)

JUDGE_ARCHETYPES_ENUM: tuple[str, ...] = (
    "kitsune_fox",
    "dragon",
    "biped_boss",
    "quadruped_mount",
    "wraith",
    "aquatic_fish",
    "weapon_3d",
    "tool_3d",
    "furniture_chest",
    "crop_plant",
    "wings_cosmetic",
    "wearable_prop",
)

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "mc_studio_generate_3d_asset",
        "title": "Generate Corpus-Calibrated 3D Blockbench Model & GIF Preview",
        "description": (
            "Generate any of the 17 corpus-calibrated 3D Minecraft assets across 4 families "
            "(bosses, weapons, furniture_crops_fishing, pets_mounts_cosmetics) as validated .bbmodel, "
            "optional vanilla 3D MC .json, Oklab textures + emissives, and pure-Python turntable/action GIFs "
            "with an inline PNG contact sheet. Pass action='list' to inspect all 17 3D presets. "
            "Automatically enforces 0 OBB interpenetration overlaps and 0 coplanar Z-fights."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["generate", "list"],
                    "default": "generate",
                    "description": "Use 'list' to inspect the 17 3D asset presets, or 'generate' to build one.",
                },
                "asset_id": {
                    "type": "string",
                    "enum": list(ASSETS_3D_ENUM),
                    "default": "solaris_greatsword_3d",
                    "description": "One of the 17 corpus-calibrated 3D presets.",
                },
                "out_dir": {
                    "type": "string",
                    "description": "Target output directory. Creates an isolated temp directory when omitted.",
                },
                "palette_override": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                    "description": "Optional material-key to #RRGGBB hex override map.",
                },
                "render_gifs": {
                    "type": "boolean",
                    "default": True,
                    "description": "Render 360-degree turntable GIF, action GIF, and 6-frame contact PNG.",
                },
                "gif_size": {
                    "type": "integer",
                    "default": 384,
                    "minimum": 128,
                    "maximum": 640,
                    "description": "Square pixel resolution of rendered GIF frames (128..640).",
                },
                "gif_frames": {
                    "type": "integer",
                    "default": 24,
                    "minimum": 8,
                    "maximum": 60,
                    "description": "Frame count per GIF (8..60).",
                },
                "attach_preview": {
                    "type": "boolean",
                    "default": True,
                    "description": "Embed the generated contact-sheet PNG directly in the MCP response.",
                },
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
    {
        "name": "mc_studio_render_blockbench_gifs",
        "title": "Render Pure-Python Blockbench (.bbmodel / .json) Turntable & Action GIFs",
        "description": (
            "Render any Blockbench .bbmodel (4.x/5.x) or Minecraft 3D item/block .json model into "
            "a 360-degree turntable GIF, keyframe action GIF, or multi-stage growth GIF plus a 6-frame "
            "contact PNG without Blender. Embeds the contact PNG inline when attach_preview=true."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "model_path": {
                    "type": "string",
                    "description": "Path to .bbmodel or MC 3D .json (required unless mode='stages').",
                },
                "stage_paths": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Ordered list of MC 3D .json stage paths when mode='stages'.",
                },
                "mode": {
                    "type": "string",
                    "enum": ["both", "turntable", "action", "stages"],
                    "default": "both",
                    "description": "Render mode: 'both', 'turntable', 'action', or 'stages'.",
                },
                "clip": {
                    "type": "string",
                    "default": "attack",
                    "description": "Animation clip name for action mode (falls back cleanly if absent).",
                },
                "out_dir": {
                    "type": "string",
                    "description": "Output folder for GIFs and contact PNG. Uses a temp folder if omitted.",
                },
                "frames": {
                    "type": "integer",
                    "default": 24,
                    "minimum": 8,
                    "maximum": 60,
                },
                "fps": {
                    "type": "integer",
                    "default": 16,
                    "minimum": 4,
                    "maximum": 60,
                },
                "size": {
                    "type": "integer",
                    "default": 384,
                    "minimum": 128,
                    "maximum": 640,
                },
                "attach_preview": {
                    "type": "boolean",
                    "default": True,
                },
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
    {
        "name": "mc_studio_audit_3d_geometry",
        "title": "Audit 3D Model Geometry (15-Axis OBB SAT, Z-Fight, Inflate & Texture Realism)",
        "description": (
            "Run 15-axis 3D OBB SAT interpenetration, coplanar Z-fighting, concentric inflate layering, "
            "vanilla MC JSON bounds/rotation validation, and optional Oklab/Jappa texture realism grading "
            "on a .bbmodel or MC 3D .json file or raw JSON string. Returns offending cube pairs and fix hints."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "model_path": {
                    "type": "string",
                    "description": "Path to a .bbmodel or MC 3D .json file.",
                },
                "model_json": {
                    "type": "string",
                    "description": "Raw JSON string of a .bbmodel or MC 3D model when not reading from disk.",
                },
                "model_format": {
                    "type": "string",
                    "enum": ["auto", "bbmodel", "mc_json"],
                    "default": "auto",
                },
                "texture_path": {
                    "type": "string",
                    "description": "Optional PNG texture path to grade with Oklab/Jappa realism scoring.",
                },
                "penetration_threshold": {
                    "type": "number",
                    "default": 0.08,
                    "minimum": 0.001,
                    "maximum": 2.0,
                },
                "include_hidden": {
                    "type": "boolean",
                    "default": False,
                },
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "mc_studio_generate_2d_or_ui_pack",
        "title": "Generate 2D Oklab Pixel-Art RPG Sprites or Family 5 UI/HUD/Font Packs",
        "description": (
            "Generate corpus-calibrated 16x16 or 32x32 Oklab split-bevel RPG pixel-art sprites "
            "(mode='sprite', pass preset='list' to enumerate all archetypes and themes) OR complete "
            "Family 5 UI/HUD/Font packs (mode='ui_pack': ornate_forge_chest_gui, mmorpg_bossbar_skill_hud, "
            "pixel_rank_badges_pack) with real MC font/*.json negative-space glyphs and inline PNG preview."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": ["sprite", "ui_pack"],
                    "default": "sprite",
                },
                "preset": {
                    "type": "string",
                    "description": "Pass 'list' to list all sprite archetypes, themes, and UI pack IDs; or '<archetype>:<theme>'.",
                },
                "archetype": {
                    "type": "string",
                    "enum": list(SPRITE_ARCHETYPES_ENUM),
                    "default": "sword",
                    "description": "2D RPG sprite archetype for mode='sprite'.",
                },
                "theme": {
                    "type": "string",
                    "enum": list(SPRITE_THEMES_ENUM),
                    "default": "solar_gold",
                    "description": "Oklab Jappa palette theme for mode='sprite'.",
                },
                "size": {
                    "type": "integer",
                    "enum": [16, 32],
                    "default": 16,
                    "description": "Canvas size in pixels (16 or 32) for mode='sprite'.",
                },
                "frames": {
                    "type": "integer",
                    "default": 1,
                    "minimum": 1,
                    "maximum": 16,
                    "description": "Animation frame count for mode='sprite' (>1 emits .png.mcmeta).",
                },
                "frametime": {
                    "type": "integer",
                    "default": 3,
                    "minimum": 1,
                    "maximum": 20,
                },
                "seed": {
                    "type": "integer",
                    "default": 0,
                },
                "asset_id": {
                    "type": "string",
                    "enum": list(UI_PACK_ENUM),
                    "default": "ornate_forge_chest_gui",
                    "description": "Family 5 UI/HUD/Font pack ID for mode='ui_pack'.",
                },
                "out_dir": {
                    "type": "string",
                    "description": "Target output folder. Creates a temp directory if omitted.",
                },
                "attach_preview": {
                    "type": "boolean",
                    "default": True,
                },
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
    {
        "name": "mc_studio_compile_multiversion_pack",
        "title": "Compile & Validate Dual-Era Minecraft Resource Pack ZIP (1.21.4 - 26.3+)",
        "description": (
            "Compile a generated studio or custom asset folder into a ZipSlip-hardened dual-era "
            "Minecraft resource pack ZIP (Format 46 MC 1.21.4 + Format 65+ MC 1.21.9-26.3 overlays, "
            "items/*.json, font/*.json, ModelEngine blueprints, and optional Nexo/ItemsAdder/ModelEngine "
            "config snippets), then run validate_resource_pack and return ok, sha256, file_count, and diagnostics."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "assets_dir": {
                    "type": "string",
                    "description": "Directory containing studio-generated or custom pack assets.",
                },
                "out_zip": {
                    "type": "string",
                    "description": "Destination .zip path (defaults to <assets_dir>/compiled_pack.zip).",
                },
                "namespace": {
                    "type": "string",
                    "default": "omnisamp",
                },
                "pack_name": {
                    "type": "string",
                    "default": "OmniStudio-ResourcePack",
                },
                "version": {
                    "type": "string",
                    "default": "1.0.0",
                },
                "description": {
                    "type": "string",
                    "default": "Dual-Era Minecraft Resource Pack (MC 1.21.4-26.3+)",
                },
                "include_plugin_snippets": {
                    "type": "boolean",
                    "default": True,
                    "description": "Return ready-to-paste Nexo, ItemsAdder, and ModelEngine YAML snippets.",
                },
            },
            "required": ["assets_dir"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
    {
        "name": "mc_devtest_audit_plugin_jar",
        "title": "Audit Plugin JAR Bytecode (Folia Thread-Safety, Sync I/O) & YAML Materials",
        "description": (
            "Run pure-Python JVM bytecode + invokedynamic/LambdaMetafactory call-graph auditing "
            "(FOLIA-001..008, IO-001..003) on a plugin .jar or project directory, plus optional "
            "Bukkit 1.21.4-26.3 Material validation on YAML UI configs. Returns severity counts, "
            "top findings with class/method/remediation, and optional SARIF 2.1.0 output."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "jar_path": {
                    "type": "string",
                    "description": "Path to a compiled plugin .jar file.",
                },
                "project_dir": {
                    "type": "string",
                    "description": "Project directory to scan for .jar files and/or YAML configs.",
                },
                "yaml_dir": {
                    "type": "string",
                    "description": "Optional directory or file of YAML UI configs for 1.21.4-26.3 Material validation.",
                },
                "use_javap": {
                    "type": "boolean",
                    "default": False,
                    "description": "Enable optional javap disassembler enrichment when JDK is installed.",
                },
                "sarif_out": {
                    "type": "string",
                    "description": "Optional output file path to write SARIF 2.1.0 JSON report.",
                },
                "max_findings": {
                    "type": "integer",
                    "default": 50,
                    "minimum": 1,
                    "maximum": 500,
                },
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "mc_world_patch_anvil_mca",
        "title": "Inspect or Atomically Patch Anvil .mca Region Files (Dry-Run Safe)",
        "description": (
            "Inspect or safely patch Minecraft Anvil .mca region files (chunk inventory, block counts, "
            "block replacement, box fill, chunk deletion, orphaned block-entity pruning, and zlib/LZ4 "
            "recompression). Defaults to dry_run=true and automatically creates a .bak backup before "
            "writing live patches."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "region_path": {
                    "type": "string",
                    "description": "Path to a single .mca file or a world region/ directory.",
                },
                "action": {
                    "type": "string",
                    "enum": ["inspect", "patch"],
                    "default": "inspect",
                },
                "dry_run": {
                    "type": "boolean",
                    "default": True,
                    "description": "Preview patch changes without modifying disk (default true).",
                },
                "replace_blocks": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                    "description": "Mapping of old block ID to new block ID for action='patch'.",
                },
                "box": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "minItems": 6,
                    "maxItems": 6,
                    "description": "Optional [x0, y0, z0, x1, y1, z1] world coordinate box.",
                },
                "fill_block": {
                    "type": "string",
                    "description": "Block ID to fill inside box (for example 'minecraft:stone').",
                },
                "delete_chunks": {
                    "type": "array",
                    "items": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "minItems": 2,
                        "maxItems": 2,
                    },
                    "description": "List of [chunk_x, chunk_z] pairs to remove from the region.",
                },
                "compression": {
                    "type": "string",
                    "enum": ["keep", "zlib", "lz4"],
                    "default": "keep",
                },
                "compact": {
                    "type": "boolean",
                    "default": False,
                },
                "center_x": {"type": "integer", "default": 0},
                "center_z": {"type": "integer", "default": 0},
                "radius": {"type": "integer", "default": 32, "minimum": 1, "maximum": 512},
                "y_min": {"type": "integer"},
                "y_max": {"type": "integer"},
                "create_backup": {
                    "type": "boolean",
                    "default": True,
                    "description": "Write a .bak backup before mutating a single .mca file when dry_run=false.",
                },
            },
            "required": ["region_path"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
    {
        "name": "mc_ops_diagnose_spark_binary",
        "title": "Decode Binary .sparkprofile Protobuf & Diagnose CPU Hotspots",
        "description": (
            "Decode a binary gzipped .sparkprofile protobuf (SamplerData.threads call tree), "
            "Spark JSON export, or Paper/Folia latest.log to pinpoint top CPU hotspot threads, "
            "methods, plugins, TPS/MSPT stalls, and concrete Paper/Folia tuning recommendations."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "profile_path": {
                    "type": "string",
                    "description": "Path to a .sparkprofile, Spark .json, or server .log file.",
                },
                "top_hotspots": {
                    "type": "integer",
                    "default": 15,
                    "minimum": 1,
                    "maximum": 100,
                },
            },
            "required": ["profile_path"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "mc_publish_compile_bundle",
        "title": "Compile Single-Source Markdown Release Bundle for All Minecraft Marketplaces",
        "description": (
            "Compile a single-source Markdown release spec (bundle_dir, markdown_path, or inline markdown_text "
            "plus metadata) into BuiltByBit BBCode, SpigotMC BBCode, Hangar MD (with Paper Hangar policy guard), "
            "Modrinth MD, GitHub Releases MD, and a <= 6000-char Discord Webhook embed payload plus SEO audit."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_dir": {
                    "type": "string",
                    "description": "Existing release bundle directory containing listing.md, metadata.json, and tags.json.",
                },
                "markdown_path": {
                    "type": "string",
                    "description": "Path to a single-source Markdown listing file.",
                },
                "markdown_text": {
                    "type": "string",
                    "description": "Inline Markdown listing content.",
                },
                "name": {"type": "string", "default": "OmniPlugin"},
                "slug": {"type": "string"},
                "title": {"type": "string"},
                "tag_line": {"type": "string"},
                "version": {"type": "string", "default": "1.0.0"},
                "price": {"type": "number", "default": 0.0, "minimum": 0.0},
                "currency": {"type": "string", "default": "USD"},
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "wiki_url": {"type": "string"},
                "support_url": {"type": "string"},
                "supported_versions": {"type": "string", "default": "1.21.4 - 1.21.11"},
                "platforms": {
                    "type": "array",
                    "items": {"type": "string"},
                    "default": ["Paper", "Folia", "Purpur"],
                },
                "changelog_md": {"type": "string"},
                "out_dir": {
                    "type": "string",
                    "description": "Optional directory to write compiled platform files.",
                },
                "run_seo_audit": {
                    "type": "boolean",
                    "default": True,
                },
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
    {
        "name": "mc_studio_prompt_to_3d",
        "title": "Compile Bilingual VI/EN Prompt to Self-Critiqued 3D Blockbench Model",
        "description": (
            "Compile any natural Vietnamese or English prompt into a validated 3D Minecraft asset "
            "(.bbmodel, optional vanilla 3D MC .json, Oklab textures + emissives, turntable/action GIFs, "
            "and optional GeckoLib 4 / AzureLib bundle) using closed-loop self-critique via omni_model_judge. "
            "Guarantees 0 OBB interpenetration overlaps and 0 coplanar Z-fights and embeds a contact PNG preview."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {
                    "type": "string",
                    "description": "Natural Vietnamese or English prompt describing the desired 3D asset.",
                },
                "out_dir": {
                    "type": "string",
                    "description": "Target output directory. Creates an isolated temp directory when omitted.",
                },
                "max_rounds": {
                    "type": "integer",
                    "default": 3,
                    "minimum": 1,
                    "maximum": 5,
                    "description": "Maximum closed-loop self-critique refinement rounds (1..5).",
                },
                "target_score": {
                    "type": "number",
                    "default": 88.0,
                    "minimum": 50.0,
                    "maximum": 100.0,
                    "description": "Early-stop judge score threshold (50.0..100.0).",
                },
                "render_gifs": {
                    "type": "boolean",
                    "default": True,
                    "description": "Render 360-degree turntable GIF, action GIF, and 6-frame contact PNG.",
                },
                "gif_size": {
                    "type": "integer",
                    "default": 384,
                    "minimum": 128,
                    "maximum": 640,
                    "description": "Square pixel resolution of rendered GIF frames (128..640).",
                },
                "gif_frames": {
                    "type": "integer",
                    "default": 24,
                    "minimum": 8,
                    "maximum": 60,
                    "description": "Frame count per GIF (8..60).",
                },
                "export_geckolib": {
                    "type": "boolean",
                    "default": False,
                    "description": "Also export a validated GeckoLib 4 / AzureLib (.geo.json + .animation.json) bundle.",
                },
                "attach_preview": {
                    "type": "boolean",
                    "default": True,
                    "description": "Embed the generated contact-sheet PNG directly in the MCP response.",
                },
            },
            "required": ["prompt"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
    {
        "name": "mc_studio_voxel_sculpt_3d",
        "title": "Sculpt 3D-Pixel Voxel Models (6 Presets or Custom Tri-View Blueprint Carving)",
        "description": (
            "Sculpt articulated 3D-pixel voxel Minecraft models with exact greedy rectangular cuboid "
            "decomposition (0 OBB overlaps, 0 Z-fights), 1px UV gutter padding, and continuous 3D voxel AO. "
            "Supports action='list' (enumerate 6 presets), action='generate' (build any preset with optional "
            "palette_override), or action='carve_triview' (carve custom Front/Side/Top ASCII blueprints into "
            ".bbmodel, MC 3D .json, blueprint PNG, turntable/action GIFs, and inline preview)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["generate", "list", "carve_triview"],
                    "default": "generate",
                    "description": "Use 'list', 'generate' (preset), or 'carve_triview' (custom 2D blueprints).",
                },
                "asset_id": {
                    "type": "string",
                    "enum": list(VOXEL_ASSETS_ENUM),
                    "default": "shrine_kitsune_mask_3dpixel",
                    "description": "3D-pixel voxel preset ID for action='generate'.",
                },
                "name": {
                    "type": "string",
                    "default": "custom_triview_3dpixel",
                    "description": "Model name for action='carve_triview'.",
                },
                "front_grid": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "H x W ASCII rows for Front (XY) blueprint in action='carve_triview'.",
                },
                "side_grid": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "H x D ASCII rows for Side (ZY) blueprint in action='carve_triview'.",
                },
                "top_grid": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "D x W ASCII rows for Top (XZ) blueprint in action='carve_triview'.",
                },
                "palette_map": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                    "description": (
                        "Map of single-character blueprint symbols to material names (e.g. 'porcelain_white') "
                        "or #RRGGBB hex colors for action='carve_triview'."
                    ),
                },
                "palette_override": {
                    "type": "object",
                    "additionalProperties": {"type": "string"},
                    "description": "Optional material-key to #RRGGBB hex override map.",
                },
                "voxel_scale": {
                    "type": "number",
                    "default": 0.75,
                    "minimum": 0.2,
                    "maximum": 4.0,
                    "description": "Blockbench units per voxel for action='carve_triview'.",
                },
                "out_dir": {
                    "type": "string",
                    "description": "Target output directory. Creates an isolated temp directory when omitted.",
                },
                "render_gifs": {
                    "type": "boolean",
                    "default": True,
                    "description": "Render turntable GIF, action GIF, and 6-frame contact PNG.",
                },
                "gif_size": {
                    "type": "integer",
                    "default": 384,
                    "minimum": 128,
                    "maximum": 640,
                    "description": "Square pixel resolution of rendered GIF frames (128..640).",
                },
                "gif_frames": {
                    "type": "integer",
                    "default": 24,
                    "minimum": 8,
                    "maximum": 60,
                    "description": "Frame count per GIF (8..60).",
                },
                "run_judge": {
                    "type": "boolean",
                    "default": True,
                    "description": "Run omni_model_judge 7-axis evaluation on the sculpted model.",
                },
                "attach_preview": {
                    "type": "boolean",
                    "default": True,
                    "description": "Embed the generated contact or blueprint PNG directly in the MCP response.",
                },
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
    {
        "name": "mc_studio_judge_model",
        "title": "Judge 3D Blockbench Models (7-Axis) or 2D Animated Sprite Sheets (5-Axis)",
        "description": (
            "Evaluate a 3D .bbmodel / MC 3D .json (mode='3d') across 7 corpus-calibrated axes "
            "(albedo, silhouette, articulation, animation physics, geometry, UV craft, VFX) OR an "
            "animated 2D sprite sheet PNG + .mcmeta (mode='2d') across 5 pixel-art axes. Returns "
            "0..100 score, letter grade, subscores, actionable fix prescriptions, and optional inline preview."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": ["3d", "2d"],
                    "default": "3d",
                    "description": "Evaluation mode: '3d' for .bbmodel/.json or '2d' for sprite strip PNG.",
                },
                "model_path": {
                    "type": "string",
                    "description": "Path to .bbmodel or MC 3D .json (for mode='3d').",
                },
                "sheet_path": {
                    "type": "string",
                    "description": "Path to animated 2D sprite strip PNG (for mode='2d').",
                },
                "mcmeta_path": {
                    "type": "string",
                    "description": "Optional path to .png.mcmeta file (for mode='2d').",
                },
                "archetype": {
                    "type": "string",
                    "enum": list(JUDGE_ARCHETYPES_ENUM),
                    "description": "Optional 3D archetype override; auto-inferred when omitted.",
                },
                "expected_palette": {
                    "oneOf": [
                        {"type": "string"},
                        {"type": "object", "additionalProperties": True},
                    ],
                    "description": "Optional palette hint string or structured palette spec for mode='3d'.",
                },
                "prompt_hints": {
                    "type": "string",
                    "description": "Optional prompt or description hint for archetype and palette scoring.",
                },
                "render_size": {
                    "type": "integer",
                    "default": 224,
                    "minimum": 96,
                    "maximum": 512,
                    "description": "Multiview rasterizer resolution for mode='3d' (96..512).",
                },
                "anim_frames": {
                    "type": "integer",
                    "default": 36,
                    "minimum": 8,
                    "maximum": 60,
                    "description": "Animation sample frame count for mode='3d' (8..60).",
                },
                "attach_preview": {
                    "type": "boolean",
                    "default": True,
                    "description": "Embed a 2x2 multiview contact PNG (mode='3d') or upscaled sprite PNG (mode='2d').",
                },
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "mc_studio_export_bb_plugin",
        "title": "Export Blockbench Desktop Plugin (.js) and/or GeckoLib 4 / AzureLib Bundle",
        "description": (
            "Export the installable Blockbench Desktop plugin (omni_studio_bb_plugin.js) and/or convert "
            "any .bbmodel into a validated GeckoLib 4 / AzureLib bundle (.geo.json, .animation.json, "
            "diffuse and emissive textures) with full Bedrock pivot/cube/keyframe verification."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["plugin", "geckolib", "both"],
                    "default": "plugin",
                    "description": "Export 'plugin' (.js), 'geckolib' bundle, or 'both'.",
                },
                "out_dir": {
                    "type": "string",
                    "description": "Destination output directory. Creates an isolated temp directory when omitted.",
                },
                "bbmodel_path": {
                    "type": "string",
                    "description": "Path to source .bbmodel file (required for action='geckolib' or 'both').",
                },
                "model_name": {
                    "type": "string",
                    "description": "Optional clean identifier override for exported GeckoLib files.",
                },
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False},
    },
]

TOOL_NAMES: tuple[str, ...] = tuple(tool["name"] for tool in TOOL_DEFINITIONS)


def _opt_str(args: dict[str, Any], key: str, default: str | None = None) -> str | None:
    val = args.get(key, default)
    if val is not None and not isinstance(val, str):
        raise ValueError(f"'{key}' must be a string.")
    return val


def _opt_int(
    args: dict[str, Any],
    key: str,
    default: int,
    *,
    lo: int | None = None,
    hi: int | None = None,
) -> int:
    val = args.get(key, default)
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"'{key}' must be an integer.")
    if lo is not None and val < lo:
        raise ValueError(f"'{key}' must be >= {lo}.")
    if hi is not None and val > hi:
        raise ValueError(f"'{key}' must be <= {hi}.")
    return val


def _opt_bool(args: dict[str, Any], key: str, default: bool) -> bool:
    val = args.get(key, default)
    if not isinstance(val, bool):
        raise ValueError(f"'{key}' must be a boolean.")
    return val


def _opt_float(
    args: dict[str, Any],
    key: str,
    default: float,
    *,
    lo: float | None = None,
    hi: float | None = None,
) -> float:
    val = args.get(key, default)
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"'{key}' must be a number.")
    fval = float(val)
    if lo is not None and fval < lo:
        raise ValueError(f"'{key}' must be >= {lo}.")
    if hi is not None and fval > hi:
        raise ValueError(f"'{key}' must be <= {hi}.")
    return fval


def _encode_png_b64(path: Path) -> str | None:
    if not path.is_file():
        return None
    return base64.b64encode(path.read_bytes()).decode("ascii")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _resolve_out_dir(out_dir_arg: str | None, prefix: str) -> Path:
    if out_dir_arg:
        p = Path(out_dir_arg).expanduser().resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p
    return Path(tempfile.mkdtemp(prefix=prefix))


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "minecraft-release"


def _handle_generate_3d_asset(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    obs = load_engine("omni_blockbench_studio")
    opp = load_engine("omni_pixelpack")

    action = _opt_str(args, "action", "generate") or "generate"
    if action == "list":
        all_assets = obs.list_assets()
        assets_3d = [item for item in all_assets if item.get("asset_id") in ASSETS_3D_ENUM]
        families: dict[str, list[dict[str, Any]]] = {}
        for item in assets_3d:
            families.setdefault(str(item.get("family", "other")), []).append(item)
        return {
            "ok": True,
            "action": "list",
            "count": len(assets_3d),
            "engine_dir": str(resolve_engine_dir()),
            "families": families,
            "assets": assets_3d,
        }, [], False

    if action != "generate":
        raise ValueError("action must be 'generate' or 'list'.")

    asset_id = _opt_str(args, "asset_id", "solaris_greatsword_3d") or "solaris_greatsword_3d"
    if asset_id not in ASSETS_3D_ENUM:
        raise ValueError(
            f"Unknown 3D asset_id '{asset_id}'. Valid 3D presets: {', '.join(ASSETS_3D_ENUM)}"
        )

    palette_override = args.get("palette_override")
    if palette_override is not None:
        if not isinstance(palette_override, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in palette_override.items()
        ):
            raise ValueError("'palette_override' must be an object mapping strings to hex colors.")

    render_gifs = _opt_bool(args, "render_gifs", True)
    gif_size = _opt_int(args, "gif_size", 384, lo=128, hi=640)
    gif_frames = _opt_int(args, "gif_frames", 24, lo=8, hi=60)
    attach_preview = _opt_bool(args, "attach_preview", True)
    out_dir = _resolve_out_dir(_opt_str(args, "out_dir"), f"mckit-3d-{asset_id}-")

    result = obs.generate_asset(
        asset_id=asset_id,
        out_dir=out_dir,
        palette_override=palette_override,
        render_gifs=render_gifs,
        gif_size=gif_size,
        gif_frames=gif_frames,
    )

    bb_path = Path(result["bbmodel_path"])
    bb_validation = opp.validate_bbmodel(bb_path, strict_geometry=True)
    obb_audit = result.get("obb_audit", {})
    overlaps = int(obb_audit.get("interpenetrating_pairs", 0))
    z_fights = int(obb_audit.get("coplanar_zfight_pairs", 0))
    passed = bool(result.get("ok")) and bb_validation.ok and overlaps == 0 and z_fights == 0

    contact_png_path: Path | None = None
    asset_dir = Path(result["asset_dir"])
    candidate_contact = asset_dir / f"{asset_id}_contact.png"
    if candidate_contact.is_file():
        contact_png_path = candidate_contact

    images: list[tuple[str, str]] = []
    if attach_preview and contact_png_path is not None:
        b64 = _encode_png_b64(contact_png_path)
        if b64:
            images.append((b64, "image/png"))

    payload: dict[str, Any] = {
        "ok": passed,
        "action": "generate",
        "asset_id": asset_id,
        "family": result.get("family"),
        "title": result.get("title"),
        "out_dir": str(out_dir),
        "asset_dir": str(asset_dir),
        "bbmodel_path": str(bb_path),
        "mc_json_path": result.get("mc_json_path"),
        "stage_json_paths": result.get("stage_json_paths"),
        "rod_json_paths": result.get("rod_json_paths"),
        "anim_png": result.get("anim_png"),
        "anim_mcmeta": result.get("anim_mcmeta"),
        "contact_png": str(contact_png_path) if contact_png_path else None,
        "preview_attached": bool(images),
        "obb_audit": obb_audit,
        "bbmodel_validation": bb_validation.to_dict(),
        "render": result.get("render", {}),
    }
    return payload, images, not passed


def _handle_render_blockbench_gifs(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    obr = load_engine("omni_bb_renderer")

    mode = _opt_str(args, "mode", "both") or "both"
    if mode not in ("both", "turntable", "action", "stages"):
        raise ValueError("mode must be one of: both, turntable, action, stages.")

    clip = _opt_str(args, "clip", "attack") or "attack"
    frames = _opt_int(args, "frames", 24, lo=8, hi=60)
    fps = _opt_int(args, "fps", 16, lo=4, hi=60)
    size = _opt_int(args, "size", 384, lo=128, hi=640)
    attach_preview = _opt_bool(args, "attach_preview", True)

    out_dir = _resolve_out_dir(_opt_str(args, "out_dir"), "mckit-bb-render-")
    outputs: dict[str, Any] = {}
    contact_png: Path | None = None

    if mode == "stages":
        stage_paths_raw = args.get("stage_paths")
        if not isinstance(stage_paths_raw, list) or not stage_paths_raw:
            raise ValueError("'stage_paths' (non-empty list of file paths) is required for mode='stages'.")
        stage_paths = [Path(str(p)).expanduser().resolve() for p in stage_paths_raw]
        missing = [str(p) for p in stage_paths if not p.is_file()]
        if missing:
            raise FileNotFoundError(f"Stage model file(s) not found: {', '.join(missing)}")
        stem = stage_paths[-1].stem
        stages_gif = out_dir / f"{stem}_stages.gif"
        contact_png = out_dir / f"{stem}_contact.png"
        frames_per_stage = max(4, frames // max(1, len(stage_paths)))
        outputs["stages"] = obr.render_multi_stage_gif(
            stage_paths,
            stages_gif,
            frames_per_stage=frames_per_stage,
            fps=fps,
            size=size,
            rotate_360=True,
            contact_png=contact_png,
        )
        outputs["stages_gif"] = str(stages_gif)
    else:
        model_path_str = _opt_str(args, "model_path")
        if not model_path_str:
            raise ValueError("'model_path' is required for mode='both', 'turntable', or 'action'.")
        model_path = Path(model_path_str).expanduser().resolve()
        if not model_path.is_file():
            raise FileNotFoundError(f"Model file not found: {model_path}")
        stem = model_path.stem
        contact_png = out_dir / f"{stem}_contact.png"

        if mode in ("both", "turntable"):
            tt_gif = out_dir / f"{stem}_turntable.gif"
            tt_contact = contact_png if mode == "turntable" else None
            outputs["turntable"] = obr.render_turntable_gif(
                model_path,
                tt_gif,
                clip="idle",
                frames=frames,
                fps=fps,
                size=size,
                contact_png=tt_contact,
            )
            outputs["turntable_gif"] = str(tt_gif)

        if mode in ("both", "action"):
            act_gif = out_dir / f"{stem}_action.gif"
            outputs["action"] = obr.render_action_gif(
                model_path,
                act_gif,
                clip=clip,
                frames=frames,
                fps=fps,
                size=size,
                contact_png=contact_png,
            )
            outputs["action_gif"] = str(act_gif)

    images: list[tuple[str, str]] = []
    if attach_preview and contact_png is not None and contact_png.is_file():
        b64 = _encode_png_b64(contact_png)
        if b64:
            images.append((b64, "image/png"))

    payload: dict[str, Any] = {
        "ok": True,
        "mode": mode,
        "out_dir": str(out_dir),
        "contact_png": str(contact_png) if (contact_png and contact_png.is_file()) else None,
        "preview_attached": bool(images),
        "renders": outputs,
    }
    return payload, images, False


def _handle_audit_3d_geometry(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    oc = load_engine("omni_corpus")
    obs = load_engine("omni_blockbench_studio")
    opp = load_engine("omni_pixelpack")

    model_path_str = _opt_str(args, "model_path")
    model_json_str = _opt_str(args, "model_json")
    model_format = _opt_str(args, "model_format", "auto") or "auto"
    texture_path_str = _opt_str(args, "texture_path")
    penetration_threshold = float(args.get("penetration_threshold", 0.08))
    include_hidden = _opt_bool(args, "include_hidden", False)

    if not model_path_str and not model_json_str:
        raise ValueError("Provide either 'model_path' or 'model_json'.")

    model_path: Path | None = None
    if model_path_str:
        model_path = Path(model_path_str).expanduser().resolve()
        if not model_path.is_file():
            raise FileNotFoundError(f"Model file not found: {model_path}")
        raw_data = json.loads(model_path.read_text(encoding="utf-8"))
    else:
        assert model_json_str is not None
        raw_data = json.loads(model_json_str)

    if not isinstance(raw_data, dict):
        raise ValueError("Model JSON root must be a JSON object.")

    detected_format = model_format
    if detected_format == "auto":
        if "meta" in raw_data and "outliner" in raw_data:
            detected_format = "bbmodel"
        elif "elements" in raw_data:
            detected_format = "mc_json"
        elif model_path is not None and model_path.suffix.lower() == ".bbmodel":
            detected_format = "bbmodel"
        else:
            detected_format = "mc_json"

    obb_audit = oc.audit_obb_geometry(
        raw_data,
        model_format=detected_format,
        include_hidden=include_hidden,
        penetration_threshold=penetration_threshold,
    )

    offending_pairs: list[str] = []
    if detected_format == "bbmodel":
        offending_pairs = obs.diagnose_obb_defects(raw_data)
    else:
        # Collect concrete pair details for MC JSON models using extracted OBBs.
        obbs, _meta = oc.extract_obbs_from_mc_json(raw_data)
        if obb_audit.get("interpenetrating_pairs", 0) > 0 or obb_audit.get("coplanar_zfight_pairs", 0) > 0:
            offending_pairs = _diagnose_mc_json_pairs(oc, obbs, penetration_threshold)

    mc_json_validation: dict[str, Any] | None = None
    bbmodel_validation: dict[str, Any] | None = None
    if detected_format == "mc_json":
        label = model_path.stem if model_path else "inline_model"
        mc_json_validation = obs.validate_mc_json_constraints(raw_data, label=label)
    elif detected_format == "bbmodel" and model_path is not None:
        bbmodel_validation = opp.validate_bbmodel(model_path, strict_geometry=True).to_dict()

    texture_realism: dict[str, Any] | None = None
    if texture_path_str:
        tex_path = Path(texture_path_str).expanduser().resolve()
        if not tex_path.is_file():
            raise FileNotFoundError(f"Texture file not found: {tex_path}")
        texture_realism = opp.score_sprite_realism(tex_path)

    overlaps = int(obb_audit.get("interpenetrating_pairs", 0))
    z_fights = int(obb_audit.get("coplanar_zfight_pairs", 0))
    concentric = int(obb_audit.get("concentric_inflate_pairs", 0))

    fix_hints: list[str] = []
    if overlaps > 0:
        fix_hints.append(
            f"Found {overlaps} interpenetrating cube pair(s) (max penetration "
            f"{obb_audit.get('max_penetration_voxels', 0)} voxels). Separate overlapping cubes by at least "
            "0.05-0.12 voxels or trim inner faces so child armor/trim sits cleanly outside parent limbs."
        )
    if z_fights > 0:
        fix_hints.append(
            f"Found {z_fights} coplanar Z-fighting face pair(s). Offset overlapping surface decals or armor "
            "plates outward by 0.04-0.12 voxels, or use positive 'inflate' layering (for example +0.15 to +0.35)."
        )
    if mc_json_validation and not mc_json_validation.get("ok", True):
        for err in mc_json_validation.get("errors", [])[:6]:
            fix_hints.append(f"Vanilla MC JSON constraint error: {err}")
    if bbmodel_validation and not bbmodel_validation.get("ok", True):
        for err in bbmodel_validation.get("errors", [])[:6]:
            fix_hints.append(f"Blockbench validation error: {err}")
    if texture_realism and float(texture_realism.get("score", 100.0)) < 75.0:
        fix_hints.append(
            f"Texture realism score is {texture_realism.get('score')}/100. Use Jappa hue-shifted Oklab ramps "
            "with darker cool shadows, warmer highlights, and clean 1px interior value stepping."
        )
    if not fix_hints:
        fix_hints.append("Geometry passed 15-axis OBB SAT with 0 overlaps and 0 coplanar Z-fights.")

    clean = (
        overlaps == 0
        and z_fights == 0
        and (mc_json_validation is None or bool(mc_json_validation.get("ok")))
        and (bbmodel_validation is None or bool(bbmodel_validation.get("ok")))
    )

    payload: dict[str, Any] = {
        "ok": clean,
        "model_path": str(model_path) if model_path else None,
        "detected_format": detected_format,
        "interpenetrating_pairs": overlaps,
        "coplanar_zfight_pairs": z_fights,
        "concentric_inflate_pairs": concentric,
        "obb_audit": obb_audit,
        "offending_pairs": offending_pairs[:40],
        "mc_json_validation": mc_json_validation,
        "bbmodel_validation": bbmodel_validation,
        "texture_realism": texture_realism,
        "fix_hints": fix_hints,
    }
    return payload, [], False


def _diagnose_mc_json_pairs(oc: Any, obbs: list[Any], threshold: float) -> list[str]:
    details: list[str] = []
    n = len(obbs)
    for i in range(n):
        for j in range(i + 1, n):
            sub = oc.audit_obb_geometry([obbs[i], obbs[j]], penetration_threshold=threshold)
            ov = int(sub.get("interpenetrating_pairs", 0))
            zf = int(sub.get("coplanar_zfight_pairs", 0))
            if ov > 0 or zf > 0:
                kind = "OVERLAP" if ov > 0 else "ZFIGHT"
                details.append(
                    f"{kind}: {obbs[i].name} <-> {obbs[j].name} "
                    f"(pen={sub.get('max_penetration_voxels', 0.0)}v)"
                )
            if len(details) >= 32:
                return details
    return details


def _handle_generate_2d_or_ui_pack(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    opp = load_engine("omni_pixelpack")
    obs = load_engine("omni_blockbench_studio")

    preset = _opt_str(args, "preset")
    mode = _opt_str(args, "mode", "sprite") or "sprite"

    if preset == "list" or _opt_str(args, "archetype") == "list":
        ui_items = [item for item in obs.list_assets() if item.get("asset_id") in UI_PACK_ENUM]
        return {
            "ok": True,
            "action": "list",
            "sprite_archetypes": list(opp.VALID_ARCHETYPES),
            "sprite_themes": list(opp.THEME_PRESETS.keys()),
            "sprite_sizes": [16, 32],
            "ui_packs": ui_items,
        }, [], False

    attach_preview = _opt_bool(args, "attach_preview", True)

    if mode == "ui_pack":
        asset_id = _opt_str(args, "asset_id", "ornate_forge_chest_gui") or "ornate_forge_chest_gui"
        if asset_id not in UI_PACK_ENUM:
            raise ValueError(f"Unknown ui_pack asset_id '{asset_id}'. Valid values: {', '.join(UI_PACK_ENUM)}")
        out_dir = _resolve_out_dir(_opt_str(args, "out_dir"), f"mckit-ui-{asset_id}-")
        result = obs.generate_asset(asset_id=asset_id, out_dir=out_dir, render_gifs=False)
        images: list[tuple[str, str]] = []
        preview_path = Path(result["preview_png"]) if result.get("preview_png") else None
        if attach_preview and preview_path is not None and preview_path.is_file():
            b64 = _encode_png_b64(preview_path)
            if b64:
                images.append((b64, "image/png"))
        payload = {
            "ok": bool(result.get("ok", True)),
            "mode": "ui_pack",
            "out_dir": str(out_dir),
            "preview_attached": bool(images),
            **result,
        }
        return payload, images, not payload["ok"]

    if mode != "sprite":
        raise ValueError("mode must be 'sprite' or 'ui_pack'.")

    archetype = _opt_str(args, "archetype", "sword") or "sword"
    theme = _opt_str(args, "theme", "solar_gold") or "solar_gold"
    if preset and preset != "list":
        if ":" in preset:
            p_arch, p_theme = preset.split(":", 1)
            if p_arch.strip():
                archetype = p_arch.strip()
            if p_theme.strip():
                theme = p_theme.strip()
        elif preset in opp.VALID_ARCHETYPES:
            archetype = preset

    if archetype not in opp.VALID_ARCHETYPES:
        raise ValueError(f"Unknown sprite archetype '{archetype}'. Valid: {', '.join(opp.VALID_ARCHETYPES)}")
    if theme not in opp.THEME_PRESETS:
        raise ValueError(f"Unknown sprite theme '{theme}'. Valid: {', '.join(opp.THEME_PRESETS.keys())}")

    size = _opt_int(args, "size", 16)
    if size not in (16, 32):
        raise ValueError("'size' must be 16 or 32.")
    frames = _opt_int(args, "frames", 1, lo=1, hi=16)
    frametime = _opt_int(args, "frametime", 3, lo=1, hi=20)
    seed = _opt_int(args, "seed", 0)
    out_dir = _resolve_out_dir(_opt_str(args, "out_dir"), f"mckit-sprite-{archetype}-")

    synth = opp.SpriteSynthesizer()
    img, mcmeta = synth.generate_sprite(
        archetype=archetype,
        theme=theme,
        size=size,
        seed=seed,
        frames=frames,
        frametime=frametime,
    )

    stem = f"{theme}_{archetype}_{size}px"
    sprite_path = out_dir / f"{stem}.png"
    img.save(sprite_path, format="PNG")

    mcmeta_path: Path | None = None
    if mcmeta is not None:
        mcmeta_path = out_dir / f"{stem}.png.mcmeta"
        mcmeta_path.write_text(json.dumps(mcmeta, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    # Grade frame 0 for Oklab/Jappa pixel-art realism metrics.
    frame0 = img.crop((0, 0, size, size)) if frames > 1 else img
    realism = opp.score_sprite_realism(frame0)

    # Upscale preview with nearest-neighbor so weak/vision models inspect crisp pixels.
    from PIL import Image

    scale = 16 if size == 16 else 8
    preview_img = frame0.resize((size * scale, size * scale), resample=Image.Resampling.NEAREST)
    preview_path = out_dir / f"{stem}_preview.png"
    preview_img.save(preview_path, format="PNG")

    images = []
    if attach_preview:
        buf = io.BytesIO()
        preview_img.save(buf, format="PNG")
        images.append((base64.b64encode(buf.getvalue()).decode("ascii"), "image/png"))

    payload = {
        "ok": True,
        "mode": "sprite",
        "archetype": archetype,
        "theme": theme,
        "size": size,
        "frames": frames,
        "seed": seed,
        "out_dir": str(out_dir),
        "sprite_png": str(sprite_path),
        "mcmeta_path": str(mcmeta_path) if mcmeta_path else None,
        "preview_png": str(preview_path),
        "preview_attached": bool(images),
        "realism_score": realism,
    }
    return payload, images, False


def _handle_compile_multiversion_pack(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    obs = load_engine("omni_blockbench_studio")
    opp = load_engine("omni_pixelpack")

    assets_dir_str = _opt_str(args, "assets_dir")
    if not assets_dir_str:
        raise ValueError("'assets_dir' is required.")
    src_root = Path(assets_dir_str).expanduser().resolve()
    if not src_root.is_dir():
        raise FileNotFoundError(f"Asset directory does not exist: {src_root}")

    namespace = (_opt_str(args, "namespace", "omnisamp") or "omnisamp").strip().lower()
    opp.validate_namespace(namespace)
    pack_name = _opt_str(args, "pack_name", "OmniStudio-ResourcePack") or "OmniStudio-ResourcePack"
    version = _opt_str(args, "version", "1.0.0") or "1.0.0"
    description = _opt_str(args, "description", "Dual-Era Minecraft Resource Pack (MC 1.21.4-26.3+)") or ""
    include_snippets = _opt_bool(args, "include_plugin_snippets", True)

    out_zip_str = _opt_str(args, "out_zip")
    zip_path = (
        Path(out_zip_str).expanduser().resolve()
        if out_zip_str
        else (src_root / f"{_slugify(pack_name)}.zip")
    )
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    engine = opp.OklabPaletteEngine()
    compiler = opp.ResourcePackCompiler(
        namespace=namespace,
        pack_name=pack_name,
        version=version,
        description=description,
        engine=engine,
    )

    files_map: dict[str, bytes] = {
        "pack.mcmeta": compiler._pack_mcmeta_bytes("universal"),
        "pack.png": opp._build_pack_icon_png(engine, theme="solar_gold", archetype="gem", compress_png=True),
    }

    registered_items: list[str] = []
    registered_blueprints: list[str] = []

    # 1. Collect studio catalog assets (both nested <family>/<asset_id> and direct <asset_id> folders).
    for spec in obs.CATALOG.values():
        candidates = [
            src_root / spec.family / spec.asset_id,
            src_root / spec.asset_id,
            src_root,
        ]
        adir = next(
            (
                c
                for c in candidates
                if c.is_dir()
                and (
                    (c / f"{spec.asset_id}.bbmodel").is_file()
                    or (c / f"{spec.asset_id}.json").is_file()
                    or (spec.is_ui_pack and (c / "assets").is_dir())
                    or (spec.is_multi_stage and (c / "starlight_berry_crop_stage_0.json").is_file())
                )
            ),
            None,
        )
        if adir is None:
            continue

        bb_file = adir / f"{spec.asset_id}.bbmodel"
        if bb_file.is_file():
            files_map[f"modelengine/blueprints/{spec.asset_id}.bbmodel"] = bb_file.read_bytes()
            if spec.asset_id not in registered_blueprints:
                registered_blueprints.append(spec.asset_id)

        if spec.is_multi_stage:
            for st in range(4):
                sname = f"starlight_berry_crop_stage_{st}"
                jp = adir / f"{sname}.json"
                tp = adir / f"{sname}.png"
                ep = adir / f"{sname}_e.png"
                if jp.is_file() and tp.is_file():
                    files_map[f"assets/{namespace}/models/item/{sname}.json"] = jp.read_bytes()
                    files_map[f"assets/{namespace}/textures/item/{sname}.png"] = tp.read_bytes()
                    if ep.is_file():
                        files_map[f"assets/{namespace}/textures/item/{sname}_e.png"] = ep.read_bytes()
                    item_def = {"model": {"type": "minecraft:model", "model": f"{namespace}:item/{sname}"}}
                    files_map[f"assets/{namespace}/items/{sname}.json"] = (
                        json.dumps(item_def, indent=2, ensure_ascii=True) + "\n"
                    ).encode("utf-8")
                    if sname not in registered_items:
                        registered_items.append(sname)
            continue

        if spec.has_mc_json:
            jp = adir / f"{spec.asset_id}.json"
            if jp.is_file():
                mc_text = jp.read_text(encoding="utf-8")
                if namespace != obs.NAMESPACE:
                    mc_text = mc_text.replace(f'"{obs.NAMESPACE}:', f'"{namespace}:')
                files_map[f"assets/{namespace}/models/item/{spec.asset_id}.json"] = mc_text.encode("utf-8")
                if spec.has_anim_texture and (adir / f"{spec.asset_id}_anim.png").is_file():
                    files_map[f"assets/{namespace}/textures/item/{spec.asset_id}.png"] = (
                        adir / f"{spec.asset_id}_anim.png"
                    ).read_bytes()
                    if (adir / f"{spec.asset_id}_anim.png.mcmeta").is_file():
                        files_map[f"assets/{namespace}/textures/item/{spec.asset_id}.png.mcmeta"] = (
                            adir / f"{spec.asset_id}_anim.png.mcmeta"
                        ).read_bytes()
                    if (adir / f"{spec.asset_id}_anim_e.png").is_file():
                        files_map[f"assets/{namespace}/textures/item/{spec.asset_id}_e.png"] = (
                            adir / f"{spec.asset_id}_anim_e.png"
                        ).read_bytes()
                elif (adir / f"{spec.asset_id}.png").is_file():
                    files_map[f"assets/{namespace}/textures/item/{spec.asset_id}.png"] = (
                        adir / f"{spec.asset_id}.png"
                    ).read_bytes()
                    if (adir / f"{spec.asset_id}_e.png").is_file():
                        files_map[f"assets/{namespace}/textures/item/{spec.asset_id}_e.png"] = (
                            adir / f"{spec.asset_id}_e.png"
                        ).read_bytes()
                item_def = {"model": {"type": "minecraft:model", "model": f"{namespace}:item/{spec.asset_id}"}}
                files_map[f"assets/{namespace}/items/{spec.asset_id}.json"] = (
                    json.dumps(item_def, indent=2, ensure_ascii=True) + "\n"
                ).encode("utf-8")
                if spec.asset_id not in registered_items:
                    registered_items.append(spec.asset_id)

        if spec.is_ui_pack:
            assets_sub = adir / "assets"
            if assets_sub.is_dir():
                for fpath in sorted(assets_sub.rglob("*")):
                    if fpath.is_file():
                        rel = fpath.relative_to(adir).as_posix()
                        files_map[rel] = fpath.read_bytes()

    # 2. Also ingest any existing assets/** folder directly under src_root (custom packs / fonts / GUIs).
    direct_assets = src_root / "assets"
    if direct_assets.is_dir():
        for fpath in sorted(direct_assets.rglob("*")):
            if fpath.is_file():
                rel = fpath.relative_to(src_root).as_posix()
                files_map.setdefault(rel, fpath.read_bytes())

    # 3. Also ingest standalone 2D sprite PNGs (excluding *_preview.png, *_contact.png, *_e.png).
    for png in sorted(src_root.glob("*.png")):
        stem = png.stem
        if stem.endswith(("_preview", "_contact", "_e", "_anim")) or stem == "pack":
            continue
        tex_key = f"assets/{namespace}/textures/item/{stem}.png"
        if tex_key in files_map:
            continue
        files_map[tex_key] = png.read_bytes()
        mcmeta_file = src_root / f"{stem}.png.mcmeta"
        if mcmeta_file.is_file():
            files_map[f"{tex_key}.mcmeta"] = mcmeta_file.read_bytes()
        model_doc = {"parent": "minecraft:item/generated", "textures": {"layer0": f"{namespace}:item/{stem}"}}
        files_map[f"assets/{namespace}/models/item/{stem}.json"] = (
            json.dumps(model_doc, indent=2, ensure_ascii=True) + "\n"
        ).encode("utf-8")
        item_def = {"model": {"type": "minecraft:model", "model": f"{namespace}:item/{stem}"}}
        files_map[f"assets/{namespace}/items/{stem}.json"] = (
            json.dumps(item_def, indent=2, ensure_ascii=True) + "\n"
        ).encode("utf-8")
        if stem not in registered_items:
            registered_items.append(stem)

    # 4. Also ingest any standalone .bbmodel files under src_root.
    for bb in sorted(src_root.rglob("*.bbmodel")):
        bp_key = f"modelengine/blueprints/{bb.name}"
        if bp_key not in files_map:
            files_map[bp_key] = bb.read_bytes()
            if bb.stem not in registered_blueprints:
                registered_blueprints.append(bb.stem)

    pack_info = opp._write_deterministic_zip(files_map, zip_path)
    validation = opp.validate_resource_pack(zip_path)
    val_dict = validation.to_dict()
    sha256_hex = _sha256_file(zip_path)

    snippets: dict[str, str] = {}
    if include_snippets:
        nexo_lines = ["# Nexo items snippet (plugins/Nexo/items/studio_items.yml)"]
        ia_lines = [f"info:\n  namespace: {namespace}\nitems:"]
        for idx, item_id in enumerate(registered_items, start=1001):
            nexo_lines.extend(
                [
                    f"{item_id}:",
                    f"  itemname: '<white>{item_id.replace('_', ' ').title()}</white>'",
                    "  material: PAPER",
                    "  Pack:",
                    f"    model: {namespace}:item/{item_id}",
                    f"    custom_model_data: {idx}",
                ]
            )
            ia_lines.extend(
                [
                    f"  {item_id}:",
                    f"    display_name: '{item_id.replace('_', ' ').title()}'",
                    "    resource:",
                    "      material: PAPER",
                    "      generate: false",
                    f"      model_path: item/{item_id}",
                ]
            )
        meg_lines = [
            "# ModelEngine v4 blueprints (copy modelengine/blueprints/*.bbmodel to plugins/ModelEngine/blueprints/)",
            "blueprints:",
        ]
        for bp in registered_blueprints:
            meg_lines.append(f"  - {bp}.bbmodel")

        snippets = {
            "nexo_yml": "\n".join(nexo_lines) + "\n",
            "itemsadder_yml": "\n".join(ia_lines) + "\n",
            "modelengine_yml": "\n".join(meg_lines) + "\n",
        }

    payload: dict[str, Any] = {
        "ok": validation.ok,
        "zip_path": str(zip_path),
        "sha256": sha256_hex,
        "file_count": len(files_map),
        "error_count": len(validation.errors),
        "warning_count": len(validation.warnings),
        "namespace": namespace,
        "registered_items": registered_items,
        "registered_blueprints": registered_blueprints,
        "pack_info": pack_info,
        "validation": val_dict,
        "config_snippets": snippets,
    }
    return payload, [], not validation.ok


def _handle_devtest_audit_plugin_jar(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    odt = load_engine("omni_devtest")

    jar_path_str = _opt_str(args, "jar_path")
    project_dir_str = _opt_str(args, "project_dir")
    yaml_dir_str = _opt_str(args, "yaml_dir")
    use_javap = _opt_bool(args, "use_javap", False)
    sarif_out_str = _opt_str(args, "sarif_out")
    max_findings = _opt_int(args, "max_findings", 50, lo=1, hi=500)

    if not jar_path_str and not project_dir_str and not yaml_dir_str:
        raise ValueError("Provide at least one of 'jar_path', 'project_dir', or 'yaml_dir'.")

    jar_targets: list[Path] = []
    if jar_path_str:
        jp = Path(jar_path_str).expanduser().resolve()
        if not jp.is_file():
            raise FileNotFoundError(f"JAR file not found: {jp}")
        jar_targets.append(jp)
    if project_dir_str:
        pdir = Path(project_dir_str).expanduser().resolve()
        if not pdir.is_dir():
            raise FileNotFoundError(f"Project directory not found: {pdir}")
        jar_targets.extend(odt.collect_target_jars(pdir, recursive=True))

    # Deduplicate jar paths while preserving order.
    seen: set[Path] = set()
    unique_jars: list[Path] = []
    for jp in jar_targets:
        if jp not in seen:
            seen.add(jp)
            unique_jars.append(jp)

    summaries = [odt.audit_single_jar(jp, use_javap=use_javap) for jp in unique_jars]

    severity_counts: dict[str, int] = {"ERROR": 0, "WARN": 0, "INFO": 0}
    flattened_findings: list[dict[str, Any]] = []
    jar_reports: list[dict[str, Any]] = []

    for s in summaries:
        jar_reports.append(
            {
                "jar_name": s.jar_name,
                "jar_path": s.jar_path,
                "platform": s.platform,
                "plugin_name": s.plugin_name,
                "plugin_version": s.plugin_version,
                "main_class": s.main_class,
                "folia_supported": s.folia_supported,
                "class_count": s.class_count,
                "max_major_version": s.max_major_version,
                "error_count": s.error_count,
                "warn_count": s.warn_count,
                "elapsed_ms": round(s.elapsed_ms, 2),
            }
        )
        for f in s.findings:
            sev = str(getattr(f, "severity", "WARN")).upper()
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
            if len(flattened_findings) < max_findings:
                fd = asdict(f) if hasattr(f, "__dataclass_fields__") else dict(vars(f))
                fd["jar_name"] = s.jar_name
                flattened_findings.append(fd)

    yaml_report: dict[str, Any] | None = None
    yaml_target: Path | None = None
    if yaml_dir_str:
        yaml_target = Path(yaml_dir_str).expanduser().resolve()
        if not yaml_target.exists():
            raise FileNotFoundError(f"YAML target not found: {yaml_target}")
    elif project_dir_str and not unique_jars:
        yaml_target = Path(project_dir_str).expanduser().resolve()

    if yaml_target is not None:
        yaml_report = odt.audit_ui_target(yaml_target)
        for yf in yaml_report.get("findings", []):
            sev = str(yf.get("severity", "WARN")).upper()
            severity_counts[sev] = severity_counts.get(sev, 0) + 1

    sarif_path: str | None = None
    if sarif_out_str:
        out_p = Path(sarif_out_str).expanduser().resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        if summaries:
            sarif_doc = odt.build_sarif_report(
                summaries,
                target_root=Path(project_dir_str).resolve() if project_dir_str else None,
            )
        elif yaml_report is not None:
            sarif_doc = odt.build_ui_sarif_report(yaml_report)
        else:
            sarif_doc = {"version": "2.1.0", "runs": []}
        out_p.write_text(json.dumps(sarif_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        sarif_path = str(out_p)

    total_errors = int(severity_counts.get("ERROR", 0))
    total_warns = int(severity_counts.get("WARN", 0))
    total_findings = sum(severity_counts.values())

    payload: dict[str, Any] = {
        "ok": total_errors == 0,
        "jars_audited": len(summaries),
        "total_findings": total_findings,
        "severity_breakdown": severity_counts,
        "error_count": total_errors,
        "warn_count": total_warns,
        "jars": jar_reports,
        "top_findings": flattened_findings,
        "yaml_audit": yaml_report,
        "sarif_path": sarif_path,
    }
    return payload, [], False


def _handle_world_patch_anvil_mca(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    osv = load_engine("omni_server")

    region_path_str = _opt_str(args, "region_path")
    if not region_path_str:
        raise ValueError("'region_path' is required.")
    region_path = Path(region_path_str).expanduser().resolve()
    if not region_path.exists():
        raise FileNotFoundError(f"Region path not found: {region_path}")

    action = _opt_str(args, "action", "inspect") or "inspect"
    if action not in ("inspect", "patch"):
        raise ValueError("action must be 'inspect' or 'patch'.")

    y_min = args.get("y_min")
    y_max = args.get("y_max")
    if y_min is not None and (isinstance(y_min, bool) or not isinstance(y_min, int)):
        raise ValueError("'y_min' must be an integer.")
    if y_max is not None and (isinstance(y_max, bool) or not isinstance(y_max, int)):
        raise ValueError("'y_max' must be an integer.")

    if action == "inspect":
        cx = _opt_int(args, "center_x", 0)
        cz = _opt_int(args, "center_z", 0)
        radius = _opt_int(args, "radius", 32, lo=1, hi=512)
        report = osv.inspect_mca(
            region_path,
            center=(cx, cz),
            radius=radius,
            y_min=y_min if y_min is not None else -64,
            y_max=y_max if y_max is not None else 319,
        )
        return {
            "ok": True,
            "action": "inspect",
            "region_path": str(region_path),
            "report": report,
        }, [], False

    dry_run = _opt_bool(args, "dry_run", True)
    create_backup = _opt_bool(args, "create_backup", True)
    compression = _opt_str(args, "compression", "keep") or "keep"
    if compression not in ("keep", "zlib", "lz4"):
        raise ValueError("compression must be 'keep', 'zlib', or 'lz4'.")
    compact = _opt_bool(args, "compact", False)

    replace_blocks = args.get("replace_blocks")
    if replace_blocks is not None and not isinstance(replace_blocks, dict):
        raise ValueError("'replace_blocks' must be an object mapping old block ID to new block ID.")

    box_arg = args.get("box")
    box_tuple: tuple[int, int, int, int, int, int] | None = None
    if box_arg is not None:
        if not isinstance(box_arg, list) or len(box_arg) != 6 or not all(isinstance(v, int) and not isinstance(v, bool) for v in box_arg):
            raise ValueError("'box' must be a list of 6 integers [x0, y0, z0, x1, y1, z1].")
        box_tuple = (box_arg[0], box_arg[1], box_arg[2], box_arg[3], box_arg[4], box_arg[5])

    fill_block = _opt_str(args, "fill_block")

    delete_chunks_arg = args.get("delete_chunks")
    delete_chunks: list[tuple[int, int]] | None = None
    if delete_chunks_arg is not None:
        if not isinstance(delete_chunks_arg, list):
            raise ValueError("'delete_chunks' must be a list of [cx, cz] pairs.")
        delete_chunks = [(int(pair[0]), int(pair[1])) for pair in delete_chunks_arg]

    backup_path: str | None = None
    if not dry_run and create_backup and region_path.is_file():
        bak = region_path.with_suffix(region_path.suffix + ".bak")
        shutil.copy2(region_path, bak)
        backup_path = str(bak)

    patch_result = osv.patch_mca(
        region_path,
        replace=replace_blocks,
        box=box_tuple,
        fill_block=fill_block,
        delete_chunks=delete_chunks,
        compression=compression,
        compact=compact,
        y_min=y_min,
        y_max=y_max,
        dry_run=dry_run,
    )
    return {
        "ok": True,
        "action": "patch",
        "dry_run": dry_run,
        "region_path": str(region_path),
        "backup_path": backup_path,
        "result": patch_result,
    }, [], False


def _handle_diagnose_spark_binary(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    osv = load_engine("omni_server")

    profile_path_str = _opt_str(args, "profile_path")
    if not profile_path_str:
        raise ValueError("'profile_path' is required.")
    profile_path = Path(profile_path_str).expanduser().resolve()
    if not profile_path.is_file():
        raise FileNotFoundError(f"Spark profile or log file not found: {profile_path}")

    top_hotspots = _opt_int(args, "top_hotspots", 15, lo=1, hi=100)
    report = osv.analyze_perf(profile_path)

    # Trim hotspot lists if very large while keeping full summary and recommendations.
    if isinstance(report.get("bottlenecks"), list):
        report["bottlenecks"] = report["bottlenecks"][:top_hotspots]
    if isinstance(report.get("flamegraph_hotspots"), list):
        report["flamegraph_hotspots"] = report["flamegraph_hotspots"][:top_hotspots]
    if isinstance(report.get("thread_hotspots"), list):
        report["thread_hotspots"] = report["thread_hotspots"][:top_hotspots]
    if isinstance(report.get("plugin_hotspots"), list):
        report["plugin_hotspots"] = report["plugin_hotspots"][:top_hotspots]

    return {
        "ok": True,
        "profile_path": str(profile_path),
        "diagnosis": report,
    }, [], False


def _handle_publish_compile_bundle(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    opb = load_engine("omni_publish")

    bundle_dir_str = _opt_str(args, "bundle_dir")
    markdown_path_str = _opt_str(args, "markdown_path")
    markdown_text = _opt_str(args, "markdown_text")
    out_dir_str = _opt_str(args, "out_dir")
    run_seo_audit = _opt_bool(args, "run_seo_audit", True)

    if not bundle_dir_str and not markdown_path_str and not markdown_text:
        raise ValueError("Provide 'bundle_dir', 'markdown_path', or 'markdown_text'.")

    temp_ctx: tempfile.TemporaryDirectory[str] | None = None
    try:
        if bundle_dir_str:
            resolved_bundle_dir = Path(bundle_dir_str).expanduser().resolve()
            if not resolved_bundle_dir.is_dir():
                raise FileNotFoundError(f"Bundle directory not found: {resolved_bundle_dir}")
        else:
            if markdown_path_str:
                md_path = Path(markdown_path_str).expanduser().resolve()
                if not md_path.is_file():
                    raise FileNotFoundError(f"Markdown file not found: {md_path}")
                listing_md = md_path.read_text(encoding="utf-8")
                default_name = md_path.stem.replace("_", " ").replace("-", " ").title()
            else:
                assert markdown_text is not None
                listing_md = markdown_text
                default_name = "OmniPlugin"

            temp_ctx = tempfile.TemporaryDirectory(prefix="mckit-publish-bundle-")
            resolved_bundle_dir = Path(temp_ctx.name)

            name = _opt_str(args, "name") or default_name
            slug = _opt_str(args, "slug") or _slugify(name)
            title = _opt_str(args, "title") or f"{name} - Minecraft Server Plugin"
            tag_line = _opt_str(args, "tag_line") or f"{name} for Paper and Folia servers"
            version = _opt_str(args, "version", "1.0.0") or "1.0.0"
            price = float(args.get("price", 0.0))
            currency = _opt_str(args, "currency", "USD") or "USD"
            wiki_url = _opt_str(args, "wiki_url") or f"https://github.com/omnisamp/{slug}/wiki"
            support_url = _opt_str(args, "support_url") or f"https://github.com/omnisamp/{slug}/issues"
            supported_versions = _opt_str(args, "supported_versions", "1.21.4 - 1.21.11") or "1.21.4 - 1.21.11"
            platforms = args.get("platforms") or ["Paper", "Folia", "Purpur"]
            tags = args.get("tags") or ["minecraft", "paper", "folia", "plugin", slug]
            changelog_md = _opt_str(args, "changelog_md") or f"## {version}\n- Initial release.\n"

            metadata = {
                "name": name,
                "slug": slug,
                "title": title,
                "tag_line": tag_line,
                "version": version,
                "price": price,
                "currency": currency,
                "wiki_url": wiki_url,
                "hub_url": wiki_url,
                "support_url": support_url,
                "supported_versions": supported_versions,
                "platforms": list(platforms),
                "java_requirement": 21,
                "languages": ["English"],
                "version_tiers": ["1.21.4", "1.21.8", "1.21.11"],
            }
            (resolved_bundle_dir / "listing.md").write_text(listing_md, encoding="utf-8")
            (resolved_bundle_dir / "metadata.json").write_text(
                json.dumps(metadata, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
            )
            (resolved_bundle_dir / "tags.json").write_text(
                json.dumps(list(tags), indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
            )
            (resolved_bundle_dir / "changelog.md").write_text(changelog_md, encoding="utf-8")

        bundle = opb.load_bundle(resolved_bundle_dir)
        compiled = opb.compile_bundle(bundle)

        written_files: dict[str, str] = {}
        if out_dir_str:
            out_dir = _resolve_out_dir(out_dir_str, "mckit-publish-out-")
            written_files = opb.write_compiled_outputs(compiled, out_dir)

        seo_audit: dict[str, Any] | None = None
        if run_seo_audit:
            seo_audit = opb.audit_seo_bundle(resolved_bundle_dir)

        serialized_issues: dict[str, list[dict[str, Any]]] = {}
        error_count = 0
        for platform_key, issue_list in compiled.issues.items():
            serialized_issues[platform_key] = [
                {"code": iss.code, "severity": iss.severity, "message": iss.message}
                for iss in issue_list
            ]
            error_count += sum(1 for iss in issue_list if str(iss.severity).lower() == "error")

        discord_embed = compiled.discord_embed
        discord_chars = len(json.dumps(discord_embed, ensure_ascii=True))

        payload: dict[str, Any] = {
            "ok": error_count == 0,
            "name": bundle.name,
            "slug": bundle.slug,
            "version": bundle.version,
            "error_count": error_count,
            "written_files": written_files,
            "metrics": compiled.metrics,
            "discord_embed_chars": discord_chars,
            "issues": serialized_issues,
            "sanitized_notes": compiled.sanitized_notes,
            "seo_audit": seo_audit,
            "outputs": {
                "builtbybit_bbcode": compiled.builtbybit_bbcode,
                "spigotmc_bbcode": compiled.spigotmc_bbcode,
                "hangar_md": compiled.hangar_md,
                "modrinth_md": compiled.modrinth_md,
                "github_release_md": compiled.github_release_md,
                "discord_embed": discord_embed,
            },
        }
        return payload, [], False
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()


def _validate_hex_map(raw: Any, field_name: str) -> dict[str, str] | None:
    if raw is None:
        return None
    if not isinstance(raw, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in raw.items()
    ):
        raise ValueError(f"'{field_name}' must be an object mapping strings to strings.")
    return dict(raw)


def _handle_prompt_to_3d(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    ops = load_engine("omni_prompt_studio")

    prompt = _opt_str(args, "prompt")
    if not prompt or not prompt.strip():
        raise ValueError("'prompt' must be a non-empty Vietnamese or English string.")

    max_rounds = _opt_int(args, "max_rounds", 3, lo=1, hi=5)
    target_score = _opt_float(args, "target_score", 88.0, lo=50.0, hi=100.0)
    render_gifs = _opt_bool(args, "render_gifs", True)
    gif_size = _opt_int(args, "gif_size", 384, lo=128, hi=640)
    gif_frames = _opt_int(args, "gif_frames", 24, lo=8, hi=60)
    export_geckolib = _opt_bool(args, "export_geckolib", False)
    attach_preview = _opt_bool(args, "attach_preview", True)
    out_dir = _resolve_out_dir(_opt_str(args, "out_dir"), "mckit-prompt3d-")

    res = ops.generate_with_self_critique(
        prompt=prompt.strip(),
        out_dir=out_dir,
        max_rounds=max_rounds,
        target_score=target_score,
        render_gifs=render_gifs,
        gif_size=gif_size,
        gif_frames=gif_frames,
    )

    files_map = res.get("files") if isinstance(res.get("files"), dict) else {}
    media_map = res.get("media") if isinstance(res.get("media"), dict) else {}
    bb_path_str = files_map.get("bbmodel")
    geckolib_res: dict[str, Any] | None = None
    geckolib_ok = True
    if export_geckolib and bb_path_str and Path(bb_path_str).is_file():
        obp = load_engine("omni_bb_plugin_gen")
        geckolib_res = obp.export_geckolib_bundle(
            bb_path_str,
            out_dir / "geckolib",
            model_name=str(res.get("slug") or Path(bb_path_str).stem),
        )
        geckolib_ok = bool((geckolib_res.get("validation") or {}).get("ok", False))

    contact_png_path: Path | None = None
    if media_map.get("contact_png"):
        cand = Path(str(media_map["contact_png"]))
        if cand.is_file():
            contact_png_path = cand
    elif isinstance(res.get("ui_result"), dict):
        ui_preview = res["ui_result"].get("preview_png")
        if ui_preview and Path(str(ui_preview)).is_file():
            contact_png_path = Path(str(ui_preview))
    elif files_map.get("blueprint_png") and Path(str(files_map["blueprint_png"])).is_file():
        contact_png_path = Path(str(files_map["blueprint_png"]))

    images: list[tuple[str, str]] = []
    if attach_preview and contact_png_path is not None:
        b64 = _encode_png_b64(contact_png_path)
        if b64:
            images.append((b64, "image/png"))

    obb_audit = res.get("obb_audit") if isinstance(res.get("obb_audit"), dict) else {}
    overlaps = int(obb_audit.get("bbmodel_overlaps", 0))
    z_fights = int(obb_audit.get("bbmodel_zfights", 0))
    passed = overlaps == 0 and z_fights == 0 and geckolib_ok

    payload: dict[str, Any] = {
        "ok": passed,
        "prompt": res.get("prompt", prompt),
        "slug": res.get("slug"),
        "pipeline": res.get("pipeline"),
        "out_dir": str(out_dir),
        "bbmodel_path": bb_path_str,
        "mc_json_path": files_map.get("mc_json"),
        "blueprint_png": files_map.get("blueprint_png"),
        "turntable_gif": media_map.get("turntable_gif"),
        "action_gif": media_map.get("action_gif"),
        "contact_png": str(contact_png_path) if contact_png_path else None,
        "preview_attached": bool(images),
        "semantic_spec": res.get("spec"),
        "judge_score": res.get("final_score"),
        "grade": res.get("final_grade"),
        "round1_score": res.get("round1_score"),
        "score_delta": res.get("score_delta"),
        "best_round": res.get("best_round"),
        "rounds": res.get("rounds", []),
        "judge": res.get("judge"),
        "obb_audit": obb_audit,
        "files": files_map,
        "media": media_map,
        "geckolib": geckolib_res,
        "elapsed_ms": res.get("elapsed_ms"),
    }
    return payload, images, not passed


def _handle_voxel_sculpt_3d(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    ovs = load_engine("omni_voxel_sculptor")
    obs = load_engine("omni_blockbench_studio")
    oc = load_engine("omni_corpus")
    obr = load_engine("omni_bb_renderer")

    action = _opt_str(args, "action", "generate") or "generate"
    if action == "list":
        presets = [
            {
                "asset_id": aid,
                "builder": ovs.VOXEL_BUILDERS[aid].__name__,
                "description": (ovs.VOXEL_BUILDERS[aid].__doc__ or "").strip(),
            }
            for aid in VOXEL_ASSETS_ENUM
            if aid in ovs.VOXEL_BUILDERS
        ]
        return {
            "ok": True,
            "action": "list",
            "count": len(presets),
            "presets": presets,
            "triview_contract": {
                "front_grid": "H x W ASCII rows (row 0 = top y=H-1)",
                "side_grid": "H x D ASCII rows (row 0 = top y=H-1, col 0 = front z=0)",
                "top_grid": "D x W ASCII rows (row 0 = front z=0, col 0 = x=0)",
                "empty_symbols": [".", " "],
                "wildcard_symbol": "*",
                "palette_map": "symbol -> material name or #RRGGBB hex",
            },
        }, [], False

    if action not in ("generate", "carve_triview"):
        raise ValueError("action must be 'generate', 'list', or 'carve_triview'.")

    palette_override = _validate_hex_map(args.get("palette_override"), "palette_override") or {}
    render_gifs = _opt_bool(args, "render_gifs", True)
    gif_size = _opt_int(args, "gif_size", 384, lo=128, hi=640)
    gif_frames = _opt_int(args, "gif_frames", 24, lo=8, hi=60)
    run_judge = _opt_bool(args, "run_judge", True)
    attach_preview = _opt_bool(args, "attach_preview", True)

    if action == "generate":
        asset_id = _opt_str(args, "asset_id", "shrine_kitsune_mask_3dpixel") or "shrine_kitsune_mask_3dpixel"
        if asset_id not in VOXEL_ASSETS_ENUM or asset_id not in ovs.VOXEL_BUILDERS:
            raise ValueError(
                f"Unknown voxel asset_id '{asset_id}'. Valid presets: {', '.join(VOXEL_ASSETS_ENUM)}"
            )
        out_dir = _resolve_out_dir(_opt_str(args, "out_dir"), f"mckit-voxel-{asset_id}-")

        asm, stats, meta = ovs.VOXEL_BUILDERS[asset_id]()
        if palette_override:
            asm.palette_override.update(palette_override)
        global_canvas = stats.pop("global_canvas")
        model_id = asset_id
        title = str(meta.get("title") or asset_id)
        display_transforms = meta["display_transforms"]
        ground_y = bool(meta.get("ground_y", False))
        yaw_deg = float(meta.get("yaw_deg", 32.0))
        pitch_deg = float(meta.get("pitch_deg", 16.0))
        judge_archetype = str(meta.get("archetype") or "wearable_prop")
        expected_palette = meta.get("expected_palette") if not palette_override else None
        action_clip = "action"
    else:
        raw_name = _opt_str(args, "name", "custom_triview_3dpixel") or "custom_triview_3dpixel"
        model_id = _slugify(raw_name).replace("-", "_")
        front_rows = args.get("front_grid")
        side_rows = args.get("side_grid")
        top_rows = args.get("top_grid")
        for grid_name, grid_val in (("front_grid", front_rows), ("side_grid", side_rows), ("top_grid", top_rows)):
            if not isinstance(grid_val, list) or not grid_val or not all(isinstance(r, str) for r in grid_val):
                raise ValueError(f"'{grid_name}' must be a non-empty list of ASCII row strings.")

        palette_map = _validate_hex_map(args.get("palette_map"), "palette_map")
        if not palette_map:
            raise ValueError("'palette_map' must be a non-empty mapping of symbol -> material name or #RRGGBB hex.")

        voxel_scale = _opt_float(args, "voxel_scale", 0.75, lo=0.2, hi=4.0)
        out_dir = _resolve_out_dir(_opt_str(args, "out_dir"), f"mckit-triview-{model_id}-")

        legend: dict[str, str | None] = {}
        eff_palette_override = dict(palette_override)
        for sym, target_val in palette_map.items():
            if len(sym) != 1:
                raise ValueError(f"palette_map keys must be single characters; got {sym!r}.")
            val = target_val.strip()
            if val.startswith("#"):
                if not re.fullmatch(r"#[0-9a-fA-F]{6}", val):
                    raise ValueError(f"Invalid hex color '{val}' for symbol '{sym}'. Expected #RRGGBB.")
                mat_key = f"custom_sym_{ord(sym):02x}"
                legend[sym] = mat_key
                eff_palette_override[mat_key] = val.upper()
            else:
                legend[sym] = val

        f_grid = ovs.parse_pixel_blueprint(front_rows, legend)
        s_grid = ovs.parse_pixel_blueprint(side_rows, legend)
        t_grid = ovs.parse_pixel_blueprint(top_rows, legend)
        canvas = ovs.carve_from_triview_blueprints(f_grid, s_grid, t_grid)
        if canvas.voxel_count() == 0:
            raise ValueError("Tri-view visual hull intersection produced 0 voxels; check grid alignment.")

        pivot = (canvas.width * 0.5, 0.0, canvas.depth * 0.5)
        part = ovs.BoneVoxelPart(
            bone_name="body",
            canvas=canvas,
            pivot_voxel=pivot,
            parent="root",
            color_idx=1,
        )
        asm, stats = ovs.sculpt_articulated_voxel_model(
            model_name=model_id,
            bone_parts=[part],
            voxel_scale=voxel_scale,
            texels_per_voxel=2,
            uv_gutter_px=1,
            palette_override=eff_palette_override,
        )
        asm.add_animation(
            "idle",
            "loop",
            1.6,
            {
                "body": [
                    ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("position", 0.8, (0.0, 0.45, 0.0), "catmullrom"),
                    ("position", 1.6, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.0, (0.0, -3.0, 0.0), "catmullrom"),
                    ("rotation", 0.8, (0.0, 3.0, 0.0), "catmullrom"),
                    ("rotation", 1.6, (0.0, -3.0, 0.0), "catmullrom"),
                ]
            },
        )
        asm.add_animation(
            "action",
            "loop",
            1.2,
            {
                "body": [
                    ("position", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("position", 0.4, (0.0, 1.2, 0.0), "catmullrom"),
                    ("position", 1.2, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.0, (0.0, 0.0, 0.0), "catmullrom"),
                    ("rotation", 0.6, (8.0, 20.0, -4.0), "catmullrom"),
                    ("rotation", 1.2, (0.0, 0.0, 0.0), "catmullrom"),
                ]
            },
        )
        global_canvas = stats.pop("global_canvas")
        title = raw_name
        display_transforms = obs.FURNITURE_DISPLAY_TRANSFORMS
        ground_y = True
        yaw_deg = 32.0
        pitch_deg = 16.0
        judge_archetype = "wearable_prop"
        expected_palette = None
        action_clip = "action"

    bb_path = out_dir / f"{model_id}.bbmodel"
    asm.export(bb_path, export_textures=True)
    bb_doc = json.loads(bb_path.read_text(encoding="utf-8"))
    obb_bb = oc.audit_obb_geometry(bb_doc, model_format="bbmodel")
    bb_overlaps = int(obb_bb.get("interpenetrating_pairs", 0))
    bb_zfights = int(obb_bb.get("coplanar_zfight_pairs", 0))

    mc_doc = ovs.export_mc_json_from_voxel_assembler(
        asm,
        texture_ref=f"{ovs.NAMESPACE}:item/{model_id}",
        display_transforms=display_transforms,
        ground_y=ground_y,
    )
    mc_val = obs.validate_mc_json_constraints(mc_doc, label=model_id)
    mc_path = out_dir / f"{model_id}.json"
    mc_path.write_text(json.dumps(mc_doc, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    bp_path = out_dir / f"{model_id}_blueprint.png"
    ovs.render_triview_blueprint_png(global_canvas, bp_path, title=title, stats=stats)

    render_info: dict[str, Any] = {}
    contact_path = out_dir / f"{model_id}_contact.png"
    if render_gifs:
        tt_path = out_dir / f"{model_id}_turntable.gif"
        act_path = out_dir / f"{model_id}_action.gif"
        tt_res = obr.render_turntable_gif(
            bb_path,
            tt_path,
            clip="idle",
            frames=gif_frames,
            fps=18,
            size=gif_size,
            pitch_deg=pitch_deg,
            start_yaw_deg=yaw_deg,
            contact_png=contact_path,
        )
        act_res = obr.render_action_gif(
            bb_path,
            act_path,
            clip=action_clip,
            frames=gif_frames,
            fps=20,
            size=gif_size,
            yaw_deg=yaw_deg,
            pitch_deg=pitch_deg,
            yaw_pan_deg=18.0,
        )
        render_info = {
            "turntable_gif": str(tt_path),
            "turntable_bytes": tt_res["gif_bytes"],
            "action_gif": str(act_path),
            "action_bytes": act_res["gif_bytes"],
            "contact_png": str(contact_path),
            "render_size": gif_size,
        }

    judge_summary: dict[str, Any] | None = None
    if run_judge:
        omj = load_engine("omni_model_judge")
        j_res = omj.judge_model(
            bb_path,
            archetype=judge_archetype,
            expected_palette=expected_palette,
            render_size=224,
            anim_frames=24,
        )
        judge_summary = {
            "score": j_res["score"],
            "grade": j_res["grade"],
            "archetype": j_res["archetype"],
            "subscores": j_res["subscores"],
            "prescriptions": [
                {"code": p["code"], "severity": p["severity"], "summary": p["summary"]}
                for p in (j_res.get("prescriptions") or [])
            ],
        }

    preview_path: Path | None = None
    if contact_path.is_file():
        preview_path = contact_path
    elif bp_path.is_file():
        preview_path = bp_path

    images: list[tuple[str, str]] = []
    if attach_preview and preview_path is not None:
        b64 = _encode_png_b64(preview_path)
        if b64:
            images.append((b64, "image/png"))

    passed = bb_overlaps == 0 and bb_zfights == 0 and bool(mc_val["ok"])
    payload: dict[str, Any] = {
        "ok": passed,
        "action": action,
        "model_id": model_id,
        "title": title,
        "out_dir": str(out_dir),
        "bbmodel_path": str(bb_path),
        "mc_json_path": str(mc_path),
        "blueprint_png": str(bp_path),
        "contact_png": str(contact_path) if contact_path.is_file() else None,
        "preview_attached": bool(images),
        "decomposition": stats,
        "obb_audit": {
            "bbmodel_overlaps": bb_overlaps,
            "bbmodel_zfights": bb_zfights,
            "mc_json_overlaps": int(mc_val["obb_audit"].get("interpenetrating_pairs", 0)),
            "mc_json_zfights": int(mc_val["obb_audit"].get("coplanar_zfight_pairs", 0)),
            "mc_json_valid": bool(mc_val["ok"]),
        },
        "media": render_info,
        "judge": judge_summary,
    }
    return payload, images, not passed


def _compose_2x2_views_png(views_dir: Path, model_name: str, out_png: Path) -> Path | None:
    from PIL import Image

    order = ("front", "side", "top", "iso")
    imgs = []
    for vname in order:
        p = views_dir / f"{model_name}_{vname}.png"
        if p.is_file():
            imgs.append(Image.open(p).convert("RGB"))
    if not imgs:
        return None
    w, h = imgs[0].size
    pad = 8
    sheet = Image.new("RGB", (w * 2 + pad * 3, h * 2 + pad * 3), (244, 244, 246))
    coords = [(pad, pad), (w + pad * 2, pad), (pad, h + pad * 2), (w + pad * 2, h + pad * 2)]
    for im, (x, y) in zip(imgs, coords):
        sheet.paste(im, (x, y))
    sheet.save(out_png, format="PNG", optimize=True)
    return out_png


def _handle_judge_model(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    omj = load_engine("omni_model_judge")

    mode = _opt_str(args, "mode", "3d") or "3d"
    if mode not in ("3d", "2d"):
        raise ValueError("mode must be '3d' or '2d'.")
    attach_preview = _opt_bool(args, "attach_preview", True)

    if mode == "3d":
        model_path_str = _opt_str(args, "model_path")
        if not model_path_str:
            raise ValueError("'model_path' is required for mode='3d'.")
        model_path = Path(model_path_str).expanduser().resolve()
        if not model_path.is_file():
            raise FileNotFoundError(f"Model file not found: {model_path}")

        archetype = _opt_str(args, "archetype")
        expected_palette = args.get("expected_palette")
        if expected_palette is not None and not isinstance(expected_palette, (str, dict)):
            raise ValueError("'expected_palette' must be a string or JSON object.")
        prompt_hints = _opt_str(args, "prompt_hints")
        render_size = _opt_int(args, "render_size", 224, lo=96, hi=512)
        anim_frames = _opt_int(args, "anim_frames", 36, lo=8, hi=60)

        images: list[tuple[str, str]] = []
        with tempfile.TemporaryDirectory(prefix="mckit-judge-views-") as tmp:
            views_dir = Path(tmp) if attach_preview else None
            report = omj.judge_model(
                model_path,
                archetype=archetype,
                expected_palette=expected_palette,
                prompt_hints=prompt_hints,
                render_size=render_size,
                anim_frames=anim_frames,
                save_views_dir=views_dir,
            )
            if attach_preview and views_dir is not None:
                contact_png = _compose_2x2_views_png(
                    views_dir, str(report.get("model") or model_path.stem), views_dir / "contact_2x2.png"
                )
                if contact_png is not None:
                    b64 = _encode_png_b64(contact_png)
                    if b64:
                        images.append((b64, "image/png"))

        payload = {
            "ok": True,
            "mode": "3d",
            "model": report.get("model"),
            "path": report.get("path"),
            "archetype": report.get("archetype"),
            "score": report.get("score"),
            "grade": report.get("grade"),
            "subscores": report.get("subscores"),
            "prescriptions": report.get("prescriptions"),
            "corpus_comparison": report.get("corpus_comparison"),
            "metrics": report.get("metrics"),
            "preview_attached": bool(images),
        }
        return payload, images, False

    sheet_path_str = _opt_str(args, "sheet_path") or _opt_str(args, "model_path")
    if not sheet_path_str:
        raise ValueError("'sheet_path' is required for mode='2d'.")
    sheet_path = Path(sheet_path_str).expanduser().resolve()
    if not sheet_path.is_file():
        raise FileNotFoundError(f"Sprite sheet PNG not found: {sheet_path}")
    mcmeta_arg = _opt_str(args, "mcmeta_path")
    mcmeta_path = Path(mcmeta_arg).expanduser().resolve() if mcmeta_arg else None

    report = omj.judge_2d_sprite_animation(sheet_path, mcmeta_path=mcmeta_path)
    images = []
    if attach_preview:
        from PIL import Image

        img = Image.open(sheet_path).convert("RGBA")
        scale = max(1, min(8, 256 // max(1, max(img.width, img.height))))
        up = img.resize((img.width * scale, img.height * scale), Image.Resampling.NEAREST)
        buf = io.BytesIO()
        up.save(buf, format="PNG")
        images.append((base64.b64encode(buf.getvalue()).decode("ascii"), "image/png"))

    payload = {
        "ok": True,
        "mode": "2d",
        "sheet_path": str(sheet_path),
        "score": report.get("score"),
        "grade": report.get("grade"),
        "frames": report.get("frames"),
        "frame_size": report.get("frame_size"),
        "subscores": report.get("subscores"),
        "prescriptions": report.get("prescriptions"),
        "metrics": report.get("metrics"),
        "preview_attached": bool(images),
    }
    return payload, images, False


def _handle_export_bb_plugin(args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    obp = load_engine("omni_bb_plugin_gen")

    action = _opt_str(args, "action", "plugin") or "plugin"
    if action not in ("plugin", "geckolib", "both"):
        raise ValueError("action must be 'plugin', 'geckolib', or 'both'.")

    out_dir = _resolve_out_dir(_opt_str(args, "out_dir"), "mckit-bb-export-")
    plugin_info: dict[str, Any] | None = None
    geckolib_info: dict[str, Any] | None = None

    if action in ("plugin", "both"):
        plugin_info = obp.export_blockbench_plugin(out_dir / obp.PLUGIN_FILENAME)

    if action in ("geckolib", "both"):
        bb_path_str = _opt_str(args, "bbmodel_path")
        if not bb_path_str:
            raise ValueError("'bbmodel_path' is required for action='geckolib' or 'both'.")
        bb_path = Path(bb_path_str).expanduser().resolve()
        if not bb_path.is_file():
            raise FileNotFoundError(f"Blockbench model file not found: {bb_path}")
        model_name = _opt_str(args, "model_name")
        gk_dir = out_dir / "geckolib" if action == "both" else out_dir
        geckolib_info = obp.export_geckolib_bundle(bb_path, gk_dir, model_name=model_name)

    passed = True
    if geckolib_info is not None:
        passed = bool((geckolib_info.get("validation") or {}).get("ok", False))

    payload: dict[str, Any] = {
        "ok": passed,
        "action": action,
        "out_dir": str(out_dir),
        "plugin": plugin_info,
        "geckolib": geckolib_info,
        "install_steps": (
            "In Blockbench Desktop: File -> Plugins -> Load Plugin from File -> select omni_studio_bb_plugin.js"
            if plugin_info is not None
            else None
        ),
    }
    return payload, [], not passed


_DISPATCH = {
    "mc_studio_generate_3d_asset": _handle_generate_3d_asset,
    "mc_studio_render_blockbench_gifs": _handle_render_blockbench_gifs,
    "mc_studio_audit_3d_geometry": _handle_audit_3d_geometry,
    "mc_studio_generate_2d_or_ui_pack": _handle_generate_2d_or_ui_pack,
    "mc_studio_compile_multiversion_pack": _handle_compile_multiversion_pack,
    "mc_devtest_audit_plugin_jar": _handle_devtest_audit_plugin_jar,
    "mc_world_patch_anvil_mca": _handle_world_patch_anvil_mca,
    "mc_ops_diagnose_spark_binary": _handle_diagnose_spark_binary,
    "mc_publish_compile_bundle": _handle_publish_compile_bundle,
    "mc_studio_prompt_to_3d": _handle_prompt_to_3d,
    "mc_studio_voxel_sculpt_3d": _handle_voxel_sculpt_3d,
    "mc_studio_judge_model": _handle_judge_model,
    "mc_studio_export_bb_plugin": _handle_export_bb_plugin,
}


def call_tool(tool_name: str, args: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]], bool]:
    """Dispatch one turnkey studio/devtest/ops/publish MCP tool call."""
    handler = _DISPATCH.get(tool_name)
    if handler is None:
        raise ValueError(f"Unknown studio bridge tool: {tool_name}")
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    return handler(args)

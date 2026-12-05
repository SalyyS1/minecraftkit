---
name: mc-pack
description: "Build and troubleshoot Minecraft resource packs and data packs: pack formats, assets/data namespaces, textures, item models, custom model data/components, fonts, sounds, atlases, predicates, delivery, merging, and version migration. Use whenever resource pack, data pack, texture, font, sound, model JSON, pack.mcmeta, or custom model data is mentioned."
---

# Minecraft Resource And Data Packs

Resolve the exact Minecraft version and pack kind first. Resource-pack and data-pack formats evolve independently and cannot be guessed from a plugin version.

## Workflow

1. Record edition/version, resource or data pack, namespace, server delivery path and client requirements.
2. Locate the shared `minecraftkit` root: sibling `../minecraftkit` after install, or `../..` from source.
3. Load `<minecraftkit-root>/references/resource-and-data-packs.md`; add model/shader references only when needed.
4. Validate `pack.mcmeta`, paths, identifiers, case, JSON schemas, parent/model references and asset conflicts.
5. Model merge priority, hash/URL delivery, acceptance status, reload behavior and older-client fallback.
6. Test with clean client cache and exact target version; report pack/data format and migration boundary.

## Turnkey 1-Call Pack & UI MCP Recipes

- Generate procedural 16x16/32x32 Oklab RPG sprites, 22 bespoke animated sprites (10 32x32 + 12 16x16 vanilla RPG/crop icons via `preset="v67_vanilla16_2d"` / `mode="vanilla_16"` / `mode="bespoke_32"`), or 6 Family 5 UI/HUD/Font packs with inline PNG previews (plus vendored `omni_pixelfx_engine` dual-buffer 120Hz PixelFX + `judge_pixelfx_effect`): call `mc_studio_generate_2d_or_ui_pack` (`{"preset": "list"}`, `{"preset": "v67_vanilla16_2d"}`, or `{"mode": "ui_pack", "asset_id": "ornate_forge_chest_gui"}`).
- Judge animated 2D sprite strips (5 pixel-art axes), 2D UI/HUD packs via `judge_ui_pack` (`mode="ui"`), or 3D pack models with Judge v8.0 (`OPAQUE_VFX_PLANE_ALPHA_WIPE`, 7 axes + `v64_style_commercial`): call `mc_studio_judge_model` (`{"mode": "2d", "sheet_path": "..."}`, `{"mode": "ui", "pack_dir": "..."}`, or `{"mode": "3d", "model_path": "..."}`).
- Sculpt 3D-pixel voxel pack assets (`mc_studio_voxel_sculpt_3d`), compile VI/Telex/Slang/Vinglish/EN prompts across 400 mappings and 83 presets (`mc_studio_prompt_to_3d`), or export Blockbench Desktop plugin v3.0.0 (11 actions) and GeckoLib 4 / AzureLib bundles (`mc_studio_export_bb_plugin`).
- Compile assets into a ZipSlip-hardened dual-era Format 46 + Format 65+ (1.21.4-26.3+) resource pack ZIP with `validate_resource_pack`, SHA-256, optional 11 enterprise server plugin YAML configs (`bundle_server_configs=true`), and optional 36 procedural `.ogg` Foley sounds (`synthesize_sounds=true`): call `mc_studio_compile_multiversion_pack` (`{"assets_dir": "...", "namespace": "omnisamp", "bundle_server_configs": true, "synthesize_sounds": true}`).

## Scope And Security

This route handles authored or authorized assets and data. Never redistribute Mojang/vendor assets or unknown copyrighted packs, embed trackers, leak local paths, or serve untrusted executable content.

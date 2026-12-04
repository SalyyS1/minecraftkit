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

- Generate corpus-calibrated 16x16/32x32 Oklab RPG sprites or Family 5 UI/HUD/Font packs (`ornate_forge_chest_gui`, `mmorpg_bossbar_skill_hud`, `pixel_rank_badges_pack`) with inline PNG previews: call `mc_studio_generate_2d_or_ui_pack` (`{"preset": "list"}`, `{"mode": "sprite", "archetype": "sword", "theme": "solar_gold"}`, or `{"mode": "ui_pack", "asset_id": "ornate_forge_chest_gui"}`).
- Compile generated or custom assets into a ZipSlip-hardened dual-era Format 46 + Format 65+ (1.21.4-26.3+) resource pack ZIP with `validate_resource_pack`, SHA-256, and Nexo/ItemsAdder/ModelEngine snippets: call `mc_studio_compile_multiversion_pack` (`{"assets_dir": "...", "namespace": "omnisamp"}`).

## Scope And Security

This route handles authored or authorized assets and data. Never redistribute Mojang/vendor assets or unknown copyrighted packs, embed trackers, leak local paths, or serve untrusted executable content.

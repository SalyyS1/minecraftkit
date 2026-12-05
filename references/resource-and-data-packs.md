# Resource And Data Packs

Use this reference with `mc:pack`. Resolve exact Minecraft version and pack kind first: resource-pack and data-pack formats evolve independently.

## Pinned 26.2 Snapshot

The Mojang 26.2 artifact inventory observed on 2026-07-15 reports:

- resource-pack format `88.0`;
- data-pack format `107.1`;
- separate item-definition graphs under `assets/minecraft/items` and model geometry under `assets/minecraft/models/item`;
- built-in dialog data and font definitions.

These are exact-artifact `VERIFIED_UPSTREAM` facts. Refresh through pinned Mojang metadata when targeting another version; never guess pack formats from a plugin version.

## Asset Layers

| Layer | Purpose | Typical hazards |
|---|---|---|
| `pack.mcmeta` | pack identity and compatibility | wrong resource/data format; unbounded compatibility claims |
| item definitions | recursive selection/condition/range/composite/special-render graph | cycles, missing model references, legacy override assumptions |
| model JSON | geometry, parents, textures, transforms | case/path mismatch, parent cycles, texture collisions |
| textures/atlases | images and stitching rules | size/memory, atlas conflicts, unauthorized assets |
| fonts | providers, glyphs, spacing/references | private-use collisions, UI spoofing, missing fallback |
| sounds | sound events and media | namespace collisions, codec/channel/size issues |
| shaders | core/include/post overrides | volatile internal interface and pack conflicts |
| dialogs/data | registry-driven UI and gameplay data | exact data format, action/input validation |

Modern CustomModelData is not safely represented as one global integer. Current ecosystems expose typed indexed channels such as flags, floats, strings and colors/tints. Allocate channels with owner, type, index/range, target versions and collision diagnostics.

## Source And Build Layout

Keep an authored source tree separate from generated/optimized artifacts:

```text
pack-source/
  assets/<namespace>/...
  data/<namespace>/...
  allocation-registry.json
  provenance.json
build/
  staged merged tree
  validation report
  final content-addressed ZIP
```

Build to staging, validate, hash and publish atomically. Retain the canonical unoptimized source pack; optimizer output is a derivative artifact.

## Merge Rules

Pack priority is order-sensitive. Detect before promotion:

- duplicate paths and incompatible file types;
- item-definition/model/parent replacements;
- atlas sources, language keys and sound-event merges;
- font provider/glyph and CustomModelData allocation collisions;
- shader program/include overrides;
- vendor-generated file ownership and stale removed files.

Never default to silent last-writer-wins. Record owner and resolution for each intentional override.

## Delivery

For server delivery:

1. Build immutable ZIP bytes and compute the exact requested hash.
2. Host over HTTPS at an allowlisted stable URL with bounded size/content type.
3. Use a new content identity/UUID when bytes change.
4. Select a variant from the actual client capability/protocol, not only server version.
5. Handle accepted, downloaded, loaded, declined, failed, timeout and disconnect states.
6. Gate pack-required gameplay through server-owned state; client success status is not authorization proof.

ViaVersion translates protocol packets, not resource-pack JSON schemas. Generate per-client variants when formats/features differ. Geyser/Bedrock needs a separate pack/fallback pipeline.

## Tooling

- [beet](https://github.com/mcbeet/beet): programmable Python build/merge pipeline; plugins execute code, so pin and audit them.
- [PackSquash](https://github.com/ComunidadAylas/PackSquash): optimization; validate transformed images/audio/JSON/GLSL on every target.
- [Spyglass](https://github.com/SpyglassMC/Spyglass): language-server/schema diagnostics; tooling acceptance is not runtime proof.
- [Blockbench](https://github.com/JannisX11/blockbench): authoring/export hub; exporter version is part of the build contract.
- [Animated Java](https://github.com/Animated-Java/animated-java): generates data/resource packs for display animation; pin Blockbench/exporter/game formats.

Vendor generators (ItemsAdder, Nexo, Oraxen, MythicCrucible and similar) own lifecycle and merge conventions. Treat their output as generated, not source of truth; use public APIs/readiness events and comply with commercial/custom licenses.

## Untrusted Input

Treat ZIP, JSON, PNG, OGG, GLSL, bbmodel and fonts as untrusted:

- reject path traversal, absolute paths, symlinks and case-collision tricks;
- cap compressed/uncompressed size, entry count, nesting, dimensions and parser depth;
- never execute Blockbench/beet plugins or downloaded converters during indexing;
- statically validate JSON/resource locations and media headers;
- record origin, author, license, checksum and redistribution scope for every asset;
- exclude secrets, local paths and tracking identifiers.

## Validation

Validate JSON/schema/references, case-sensitive paths, cycles, allocation conflicts, pack formats, ZIP safety, exact hash and clean-client load. Test pack rejection/failure, cache invalidation, reload, proxy transfer and every declared client variant.

## Original Addon Pattern

`ORIGINAL_DESIGN`: a capability-aware pack compiler can combine owned RPG/item/model sources, allocate typed item/glyph channels, emit version-specific Java variants plus a Geyser fallback, then publish an immutable provenance manifest. The original composition is the conflict-aware multi-client build graph; no vendor is claimed to provide the whole pipeline.

## Deploying To Nexo, CraftEngine Or ItemsAdder

To turn an authored vanilla pack plus an item spec into plugin-native configs, use the MCP tool `mc_pack_deploy_custom_content`. It covers items, note-block blocks, furniture, and CraftEngine ModelEngine furniture. Run `generate` or `plan` first: `plan` shows a diff and writes nothing. `apply` writes a backup set under `.mckit-backups/<backup_id>/` before replacing any file. `rollback` restores that backup set. Reload is optional and goes through RCON (`nexo reload`, `ce reload all`, `iazip`). The tool emits only keys verified against each plugin's docs. See `docs/custom-content-deploy.md` for the spec format, the emitted keys and their sources.

## Authoring Art with Aseprite

To draw or edit pixel art headlessly in Aseprite and export it as vanilla pack assets, use `mc_aseprite_draw_sprite`, `mc_aseprite_export_pack_asset` and `mc_pack_validate_textures` (the CLI is `scripts/aseprite_pack_tools.py`). They export item textures with `items/` definitions, frame-duration `.mcmeta` animations, GUI sprites, bitmap font glyphs, equipment layers and trim patterns (26.3+ palette mcmeta, 1.21.11-26.2 atlas entry). See [docs/aseprite-resource-pack-pipeline.md](../docs/aseprite-resource-pack-pipeline.md).

## Turnkey Procedural Sprites, UI/Font Packs & Dual-Era Compilation

When Aseprite is not required or you need corpus-calibrated pixel art, custom Chest GUIs/HUDs/fonts, or a verified multi-version pack ZIP in 1 call:

- **2D Oklab RPG sprites, 22 bespoke animated sprites, 6 Family 5 UI/HUD/Font packs, and `omni_pixelfx_engine` 2D VFX** (`mc_studio_generate_2d_or_ui_pack`):
  - Enumerate all archetypes, themes, 22 bespoke animated sprites (10 32x32 + 12 16x16 vanilla RPG/crop icons), and 6 UI pack IDs: `{"preset": "list"}`.
  - Generate procedural 16x16/32x32 sprites (`{"mode": "sprite", "archetype": "sword", "theme": "solar_gold", "size": 16, "frames": 4}`), individual bespoke icons (`{"mode": "vanilla_16", "sprite_id": "pyro_fireball_skill_16"}` or `{"mode": "bespoke_32", "sprite_id": "solaris_katana_glint_2d"}`), or full animated packs (`{"preset": "v67_vanilla16_2d"}` / `{"preset": "v64_anim_2d"}`).
  - Generate any of 6 Family 5 UI/HUD/Font packs (`ornate_forge_chest_gui`, `mmorpg_bossbar_skill_hud`, `pixel_rank_badges_pack`, `exotic_pregame_sanctuary_menu_pack`, `exotic_cinematic_hud_dialogue_pack`, `exotic_six_orders_skill_stat_pack`) with real `font/*.json` (370 negative-space glyphs) and inline PNG preview: `{"mode": "ui_pack", "asset_id": "ornate_forge_chest_gui"}`.
- **Judge 2D animated sprites, 2D UI packs (`judge_ui_pack`), or 3D pack models (Judge v8.0 + `OPAQUE_VFX_PLANE_ALPHA_WIPE`)** (`mc_studio_judge_model`):
  - Score animated 2D sprite strips across 5 pixel-art axes (`palette_lock`, `silhouette_readability`, `motion_and_loop`, `smear_and_energy_arcs`, `oklab_realism`): `{"mode": "2d", "sheet_path": "/path/to/sprite.png"}`.
  - Score 2D GUI/HUD/badge packs across 5 Oklab and pixel-art craft axes via `judge_ui_pack`: `{"mode": "ui", "pack_dir": "/path/to/ui_pack_dir"}`.
  - Score 3D `.bbmodel` or MC 3D `.json` models across 7 corpus-calibrated axes + `v80_clean_skin_audit` + `OPAQUE_VFX_PLANE_ALPHA_WIPE` + `v64_style_commercial` diagnostics: `{"mode": "3d", "model_path": "/path/to/model.bbmodel", "target_style_school": "auto", "strict_commercial": true}`.
- **3D-pixel voxel sculpting & bilingual prompt-to-3D pack assets** (`mc_studio_voxel_sculpt_3d`, `mc_studio_prompt_to_3d`, `mc_studio_export_bb_plugin`):
  - Sculpt 3D-pixel items/masks/props from presets or custom tri-view ASCII blueprints (`mc_studio_voxel_sculpt_3d`), compile VI/Telex/Slang/Vinglish/EN prompts across 400 mappings and 83 presets (`mc_studio_prompt_to_3d`), or export Blockbench Desktop plugin v3.0.0 (11 actions) and GeckoLib 4 / AzureLib bundles (`mc_studio_export_bb_plugin`).
- **Compile & validate dual-era resource pack ZIP + 11 enterprise server configs + 36 `.ogg` Foley sounds** (`mc_studio_compile_multiversion_pack`):
  - Pass `{"assets_dir": "/path/to/generated_assets", "namespace": "omnisamp", "bundle_server_configs": true, "synthesize_sounds": true}` to build a ZipSlip-hardened dual-era pack ZIP (Format 46 for 1.21.4 + Format 65+ for 1.21.9-26.3+), bundle 11 enterprise YAML server configs (`MythicMobs`, `ModelEngine v4`, `MCPets`, `Nexo`, `ItemsAdder`, `CraftEngine`, `CustomCrops`, `BetterHUD`, `TAB`, `HMCCosmetics`), synthesize 36 procedural `.ogg` Foley sounds + `sounds.json`, run `validate_resource_pack`, and compute SHA-256.

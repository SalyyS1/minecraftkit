# Models And Animation

Use this reference with `mc:model`. To design, shape, texture, rig or animate a model, read the [Model craft playbook](model-craft-playbook.md) first; this page covers runtimes, exporters and studio tools. Choose the runtime first; a Blockbench project or model JSON does not determine how Minecraft renders or animates it.

## Runtime Matrix

| Runtime | Client mod | Delivery | Main use |
|---|---:|---|---|
| vanilla item/block model | no | resource pack | static/custom item and block appearance |
| display-entity animation | no | data pack/functions plus optional resource pack | server-driven transforms and vanilla-client models |
| Animated Java | no runtime mod | generated data/resource packs | Blockbench-authored display animation |
| GeckoLib 5 | yes | loader mod + model/animation resources | client-rendered entity/item/block skeletal animation |
| AzureLib | yes | loader mod + resources | separate GeckoLib-4-derived animator ecosystem |
| playerAnimator | yes | client library | player pose layers |
| EMF/ETF | yes | client mods + compatible packs | OptiFine-style entity model/texture features |
| ModelEngine | no client mod, pack required | commercial server plugin + per-viewer projection | modeled server entities/bones/animations |

Do not describe GeckoLib/AzureLib as server-only resource packs. Do not describe display animation as client skeletal rendering.

## Blockbench Contract

Blockbench is an authoring and plugin host. Pin:

- Blockbench version and native bbmodel/project format;
- model format/codec and exporter/plugin version/checksum;
- Java/Bedrock/OptiFine/generic coordinate convention;
- target game, loader/runtime and resource/data-pack formats;
- texture sources/licenses and generated asset manifest.

Relevant extension surfaces include plugin lifecycle, `Codec`, `ModelFormat`, project, cube/mesh/group, animation/keyframe and Molang concepts. Blockbench plugins are executable JavaScript; never auto-install/execute registry entries during research. Inspect source, permissions, checksum, supported Blockbench range and license first.

## Authoring Worksheet

```text
edition/game/loader:
runtime and exact version:
Blockbench + exporter version:
coordinate axes, units and origin:
pivots and bone hierarchy:
texture atlas/resolution/UV rules:
animations, loops, controllers, transitions and keyframes:
events: sound, particle, function/custom callback:
runtime identifier map:
hitbox/collision authority:
LOD/culling/update budget:
fallback visual:
```

Normalize and validate model, bone, locator, variant and animation IDs. Keep stable gameplay IDs separate from authored/render identifiers.

## Animated Java

Animated Java exports Blockbench work into Minecraft data/resource-pack behavior using display entities. Pin the exporter and required Blockbench version. Function/script keyframes execute within server/data-pack permission context and need review.

Budget display count, summon/removal, transform update rate and per-viewer visibility. Test reload, interrupted animation and cleanup. Custom textures/models still require a pack even if some vanilla assets do not.

## GeckoLib 5

GeckoLib 5 provides loader-specific client animation/rendering for entities, items and blocks. Pin GeckoLib major, Minecraft, loader and Java; GeckoLib 4 examples are not interchangeable.

Design per-instance animatable identity, cache lifecycle, controller concurrency/priorities, network synchronization and keyframe side effects. Sound/particle/custom callbacks must run on the correct side and be deduplicated against prediction/replay.

## AzureLib And Player/Entity Features

AzureLib is a separate GeckoLib-4-derived system with its own animator/controllers; use only on its exact supported line. playerAnimator, EMF and ETF inject into sensitive client render paths and may conflict with cosmetics, armor, first-person, shaders and renderer replacements. Test the whole client mod stack.

## ModelEngine Integration

For the authorized ModelEngine R4.1.0 artifact, use the verified API catalog rather than implementation bodies. Prefer the public facade/provider, modeled entity/active model, animation handler, bone/behavior/render and viewer APIs. Bind through an owned adapter so plugin readiness, reload and absence do not leak across gameplay code.

ModelEngine bones/viewer entities are projections. Rebuild them from stable server state after reload; clean forced viewers; profile packet volume, bones, culling and LOD. Match the paid artifact with its generated resource pack.

## Budgets

Define caps for texture bytes/dimensions, cubes/meshes, bones, keyframes, animation duration, concurrent controllers, display elements, particles/sounds and per-viewer update bandwidth. Use culling, visibility range, LOD/update tiers and shared immutable frames.

## Security And Provenance

- Do not copy commercial models, default vendor packs or marketplace assets.
- Treat bbmodel/JSON/textures/plugins/exporters as untrusted input.
- Reject path traversal, oversized/recursive structures, non-finite transforms and invalid identifiers.
- Pin every tool/runtime dependency and retain asset author/license/checksum.
- Do not let model/function keyframes execute arbitrary commands without an allowlist and server authorization.

## Validation

Test static format validation, exporter reproducibility, exact runtime load, resource reload, animation transitions/interruptions, culling, transforms/pivots, hitbox separation, join/respawn/world change, unload/disable cleanup and fallback. For client mods, include renderer/shader/cosmetic compatibility.

## Turnkey Blockbench 3D Studio MCP Tools

Use the built-in pure-Python studio tools (zero Blender dependency) for 1-call generation, bilingual prompt-to-3D compilation, 3D-pixel voxel sculpting, rendering, 7-axis judging, GeckoLib/Blockbench export, and geometry auditing:

- **Compile any Vietnamese, Telex, Slang, Vinglish, or English prompt to a self-critiqued 3D model** (`mc_studio_prompt_to_3d`):
  - Pass `{"prompt": "nu kiem vu tinh van", "style_school": "auto", "ensure_commercial_anims": true, "chroma_variants": ["crimson", "frost"], "max_rounds": 3, "target_score": 88.0, "render_gifs": true, "export_geckolib": false}` (supports SCHEMA_VERSION 11.0, 400 bilingual VI/Telex/Slang/Vinglish/EN prompt mappings across all 83 studio presets and 6 Creator Style Schools: `cinematic_boss`, `vanilla_plus`, `ornate_fantasy`, `chibi_plush`, `anime_figurine`, `animated_relic_64x`).
  - Runs closed-loop Judge v8.0/v7.2 self-critique, ensures full 5-state boss/pet/mount or 7-clip Crop Physics animations, optionally synthesizes Oklch Chroma skin variants, guarantees 0 OBB overlaps and 0 coplanar Z-fights, writes `.bbmodel` + optional MC `.json` + turntable/action GIFs + optional GeckoLib 4 / AzureLib bundle, and embeds the contact PNG inline.
- **Remake or de-jam any existing `.bbmodel`** (`mc_studio_remake_model`):
  - Supports `mode="clean_dejam"` (Remaker v3 `dejam_overlapping_bricks` + tight socket weld preserving smooth Clean-Skin atlas), `mode="full_refactor"`, `mode="weld_only"`, and `mode="diagnose"`, plus optional `dejam_bricks=true`, scoring Before vs After with Judge v7.1/v7.2/v8.0 and R8 craft metrics.
- **Sculpt 3D-pixel voxel models or carve custom tri-view blueprints** (`mc_studio_voxel_sculpt_3d`):
  - List all 6 presets (`shrine_kitsune_mask_3dpixel`, `snow_bunny_plushie_3dpixel`, `jade_dragon_totem_3dpixel`, `celestial_moon_blade_3dpixel`, `royal_crown_halo_3dpixel`, `arcane_lantern_staff_3dpixel`): `{"action": "list"}`.
  - Generate any preset with optional `palette_override`: `{"action": "generate", "asset_id": "shrine_kitsune_mask_3dpixel", "render_gifs": true}`.
  - Carve custom 2D Front (XY), Side (ZY), and Top (XZ) ASCII pixel grids via 3D Visual Hull -> Greedy Rectangular Cuboids (0/0 OBB guarantee): `{"action": "carve_triview", "name": "jade_idol", "front_grid": [...], "side_grid": [...], "top_grid": [...], "palette_map": {"X": "#FFFFFF", "G": "gold_filigree"}}`.
- **Judge 3D models (Judge v8.0 Clean-Skin + `OPAQUE_VFX_PLANE_ALPHA_WIPE` + v7.2 + R8 Craft), animated 2D sprite sheets (5 axes), or 2D UI packs (`judge_ui_pack`)** (`mc_studio_judge_model`):
  - 3D mode: `{"mode": "3d", "model_path": "/path/to/model.bbmodel", "target_style_school": "chibi_plush", "strict_commercial": true}` returns 0..100 score, letter grade, 7 corpus-calibrated subscores, `human_calibrated_v80_score`, `v80_clean_skin_audit`, `OPAQUE_VFX_PLANE_ALPHA_WIPE` thin-plane audit, `human_calibrated_v72_score`, `v72_critic_calibrated_audit`, `v64_style_commercial` diagnostics, R8 `r8_craft_score`, concrete fix prescriptions, and an inline 2x2 multiview contact PNG.
  - 2D mode: `{"mode": "2d", "sheet_path": "/path/to/sprite.png", "mcmeta_path": "/path/to/sprite.png.mcmeta"}` returns 0..100 score across 5 pixel-art axes plus an upscaled inline preview.
  - UI mode: `{"mode": "ui", "pack_dir": "/path/to/ui_pack_dir"}` audits a 2D GUI/HUD/badge pack across 5 Oklab and pixel-art craft axes via `judge_ui_pack`.
- **Export Blockbench Desktop plugin v3.0.0 (11 actions) & GeckoLib 4 / AzureLib bundles** (`mc_studio_export_bb_plugin`):
  - Export the installable Blockbench Desktop plugin v3.0.0 (`omni_studio_bb_plugin.js`, 11 interactive actions including `omni_weld_and_fix_pivots`): `{"action": "plugin", "out_dir": "/path/to/out"}`.
  - Convert any `.bbmodel` into a validated GeckoLib 4 / AzureLib bundle (`.geo.json`, `.animation.json`, diffuse + emissive textures): `{"action": "geckolib", "bbmodel_path": "/path/to/model.bbmodel"}` (or `action="both"`).
- **List or generate all 83 flagship studio catalog presets (77 3D models + 6 UI packs)** (`mc_studio_generate_3d_asset`):
  - List all 83 presets: `{"action": "list"}` across 6 Exotic Order weapons, 4 Exotic scenes/catapult, 8 Clean-Skin v9.6b Anatomy & Smooth-Skin flagships (incl. `celestial_blade_dancer_heroine` and `silverfang_fenrir_guardian`), bosses, hybrid bosses, Centennial v7.9 masters, R8 feathered masters, Next-Gen watertight masters, 6 Creator Style Schools, weapons/relics, furniture/crops/fishing, pets/mounts/cosmetics, 9 Kill Effects, 9 3D Scenes, and 6 Family 5 UI/HUD/Font packs.
  - Generate with auto-validation and inline preview: `{"asset_id": "celestial_blade_dancer_heroine", "render_gifs": true, "gif_size": 384}`. Enforces 0 OBB overlaps and 0 coplanar Z-fights automatically.
- **Render turntable, action, or multi-stage GIFs** (`mc_studio_render_blockbench_gifs`):
  - Single `.bbmodel` or MC 3D `.json`: `{"model_path": "/path/to/model.bbmodel", "mode": "both", "clip": "attack", "frames": 24, "size": 384}`.
  - Multi-stage crop/item progression: `{"mode": "stages", "stage_paths": ["stage_0.json", "stage_1.json", "stage_2.json", "stage_3.json"]}`.
  - Embeds a 6-frame contact PNG directly in the MCP response for visual verification.
- **Audit 3D geometry & texture realism** (`mc_studio_audit_3d_geometry`):
  - Pass `model_path` (`.bbmodel` or `.json`) or inline `model_json` plus optional `texture_path`.
  - Runs 15-axis 3D OBB SAT interpenetration detection, coplanar Z-fight detection, concentric `inflate` checks, vanilla MC JSON bounds/rotation checks, and Oklab/Jappa texture realism grading, returning offending cube pairs and actionable fix hints.

## Primary References

- [Blockbench formats](https://www.blockbench.net/wiki/blockbench/formats/)
- [Blockbench plugin development](https://www.blockbench.net/wiki/docs/plugin/)
- [Animated Java](https://github.com/Animated-Java/animated-java)
- [GeckoLib](https://github.com/bernie-g/geckolib)
- [AzureLib](https://github.com/AzureDoom/AzureLib)

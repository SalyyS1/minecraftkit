---
name: mc-model
description: "Design Minecraft 2D/3D model and animation pipelines with Blockbench, bbmodel, Java/Bedrock model formats, GeckoLib, AzureLib, Animated Java, bones, rigs, keyframes, display entities, and server model engines. Use whenever Blockbench, model, animation, rig, bone, GeckoLib, AzureLib, or Animated Java is mentioned."
---

# Minecraft Models And Animation

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.

Choose the runtime before the authoring format. A Blockbench project is not itself a Minecraft runtime contract.

## Workflow

1. Record Java/Bedrock edition, loader/server-only target, model runtime, Minecraft version and export format.
2. Load `KIT/references/models-and-animation.md` and exact tool/runtime source records.
3. When authoring or restyling, load `KIT/references/model-craft-playbook.md` and follow its order of work: idea, blockout, shapes, bones, texture, cutout planes, animation. Write new models with `KIT/scripts/model_kit.py` (shapes, painted textures, eased clips, item model export). Copy the idea, not the shapes, from `site/src/*.py` of the repository.
   - A creature with phases and several attacks: also load `KIT/references/boss-craft.md`.
   - A clip that plays in plain Minecraft without a plugin, for example a kill effect: `KIT/scripts/clip_pack.py`, example in `showcase/kill-effects/` of the repository.
   - Furniture players can place, sit on or switch without a plugin: section "Furniture In Vanilla" of `models-and-animation.md`.
4. Define coordinate system, pivots, bone hierarchy, texture atlas, animation controllers/keyframes and export constraints.
5. Map authored identifiers to runtime assets/code; version and validate both sides together.
6. Run `KIT/scripts/model_craft_check.py <file> --kind <kind>`, render the model, look at it, and fix the weakest point. Repeat two or three times.
7. Test culling, interpolation, transforms, hitboxes, LOD/viewer cleanup and fallback visuals.

## MCP tools

When the MCKit MCP server is connected: `mc_studio_audit_3d_geometry` finds overlapping and flickering faces, `mc_studio_render_blockbench_gifs` renders any `.bbmodel`, `mc_studio_export_bb_plugin` converts to GeckoLib, `mc_studio_remake_model` repairs an existing file, `mc_studio_generate_3d_asset` lists ready-made presets. A preset is a starting point: compare it with the playbook before you hand it over.

## Scope And Security

This route handles authorized model/animation workflows. Do not copy commercial models, bypass marketplace licensing, execute untrusted Blockbench plugins, or imply format compatibility without an exporter/runtime match.

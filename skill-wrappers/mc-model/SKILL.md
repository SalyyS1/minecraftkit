---
name: mc-model
description: "Design Minecraft 2D/3D model and animation pipelines with Blockbench, bbmodel, Java/Bedrock model formats, GeckoLib, AzureLib, Animated Java, bones, rigs, keyframes, display entities, and server model engines. Use whenever Blockbench, model, animation, rig, bone, GeckoLib, AzureLib, or Animated Java is mentioned."
---

# Minecraft Models And Animation

Choose the runtime before the authoring format. A Blockbench project is not itself a Minecraft runtime contract.

## Workflow

1. Record Java/Bedrock edition, loader/server-only target, model runtime, Minecraft version and export format.
2. Locate the shared `minecraftkit` root: sibling `../minecraftkit` after install, or `../..` from source.
3. Load `<minecraftkit-root>/references/models-and-animation.md` and exact tool/runtime source records.
4. When authoring or restyling, load `<minecraftkit-root>/references/model-craft-playbook.md` and follow its order of work: idea, blockout, shapes, bones, texture, cutout planes, animation.
5. Define coordinate system, pivots, bone hierarchy, texture atlas, animation controllers/keyframes and export constraints.
6. Map authored identifiers to runtime assets/code; version and validate both sides together.
7. Run `<minecraftkit-root>/scripts/model_craft_check.py <file> --kind <kind>`, render the model, look at it, and fix the weakest point. Repeat two or three times.
8. Test culling, interpolation, transforms, hitboxes, LOD/viewer cleanup and fallback visuals.

## Turnkey 1-Call Studio MCP Recipes

- Remake / rebuild / refactor any `.bbmodel` via Remaker v3 with `clean_dejam` (`dejam_overlapping_bricks`, preserves smooth skin atlas), CSG welding, socket embedding, child-horn gap fixing, R8 traveling-wave follow-through, 4-phase combat hitstop + root bounce (0 Molang), and flipbook-safe texel-density UV normalization: call `mc_studio_remake_model` (`{"bbmodel_path": "...", "mode": "clean_dejam"}` or `{"bbmodel_path": "...", "mode": "full_refactor", "apply_r8_motion_craft": true, "normalize_uvs": true}`).
- Compile any VI/Telex/Slang/Vinglish/EN prompt (SCHEMA 11.0, 400 bilingual mappings, 83 presets, 6 Creator Style Schools) to a Judge v8.0/v7.2 self-critiqued `.bbmodel` (+ 5-state/7-clip commercial anims, optional Chroma variants, GIFs, GeckoLib 4 bundle, and inline contact PNG): call `mc_studio_prompt_to_3d` (`{"prompt": "nu kiem vu tinh van", "style_school": "auto", "chroma_variants": ["crimson", "frost"]}`).
- Sculpt 6 3D-pixel voxel presets or carve custom Front/Side/Top ASCII pixel grids via 3D Visual Hull -> Greedy Cuboids (0/0 OBB): call `mc_studio_voxel_sculpt_3d` (`{"action": "list"}`, `{"action": "generate", "asset_id": "shrine_kitsune_mask_3dpixel"}`, or `{"action": "carve_triview", "front_grid": [...], "side_grid": [...], "top_grid": [...], "palette_map": {...}}`).
- Score 3D `.bbmodel`/MC `.json` with Judge v8.0/v7.2/v7.1 (`human_calibrated_v80_score`, `v80_clean_skin_audit`, `OPAQUE_VFX_PLANE_ALPHA_WIPE`, `human_calibrated_v72_score`, `v72_critic_calibrated_audit`, `human_calibrated_score`, `r8_craft_score`) (`mode="3d"`), animated 2D sprite sheets across 5 axes (`mode="2d"`), or 2D GUI/HUD packs via `judge_ui_pack` (`mode="ui"`): call `mc_studio_judge_model` (`{"mode": "3d", "model_path": "...", "target_style_school": "chibi_plush", "strict_commercial": true}`).
- Export Blockbench Desktop plugin v3.0.0 (`omni_studio_bb_plugin.js`, 11 interactive actions including `omni_weld_and_fix_pivots`) and/or convert any `.bbmodel` to a validated GeckoLib 4 / AzureLib bundle: call `mc_studio_export_bb_plugin` (`{"action": "plugin"}` or `{"action": "both", "bbmodel_path": "..."}`).
- Generate any of 83 flagship studio catalog presets (77 3D models incl. 6 Exotic Order weapons, 4 Exotic scenes/catapult, 8 Clean-Skin v9.6b flagships such as `celestial_blade_dancer_heroine` and `silverfang_fenrir_guardian`, Centennial v7.9 masters, R8 feathered masters, Next-Gen watertight masters, glossy weapons, 9 Kill Effects, 9 3D Scenes + 6 UI packs) with optional 10-Plugin Ecosystem YAML/JSON configs and inline preview: call `mc_studio_generate_3d_asset` (`{"action": "list"}` or `{"asset_id": "celestial_blade_dancer_heroine", "compile_ecosystem_configs": true, "render_gifs": true}`).
- Render any existing `.bbmodel` (4.x/5.x) or MC 3D `.json` without Blender: call `mc_studio_render_blockbench_gifs` (`{"model_path": "...", "mode": "both", "clip": "attack"}` or `mode="stages"` with `stage_paths`).
- Run 15-axis 3D OBB SAT overlap, coplanar Z-fight, concentric `inflate`, MC JSON bounds, and Oklab texture realism checks: call `mc_studio_audit_3d_geometry` (`{"model_path": "..."}`).

## Scope And Security

This route handles authorized model/animation workflows. Do not copy commercial models, bypass marketplace licensing, execute untrusted Blockbench plugins, or imply format compatibility without an exporter/runtime match.

# Unified SalyVn / SalyyS1 Minecraft Toolchain Suite (`mc:suite`)

MinecraftKit unifies all 10 open-source SalyyS1 Minecraft engineering tools behind `mc_suite_catalog`, `mc_suite_orchestrate`, and `mc_run_qa_pipeline`.

## Integrated Repositories

| Tool | Role | Category |
| --- | --- | --- |
| `mcstage` | Real Paper/Folia/Purpur integration runner with crash-guard MCS001-MCS017, Folia lag/recovery, RCON fault injection, JUnit & SARIF | `runtime-testing` |
| `shadersmith` | GLSL core/post-effect validator, std140 UBO layout checker & 26.3 migrator | `shaders` |
| `packmigrate` | Deterministic 1.20..26.3 CustomModelData & overlay migrator with perceptual dedup | `resource-pack` |
| `packmerge` | Deterministic resource pack union compiler (item models, fonts, sounds, lang, atlases) | `resource-pack` |
| `glyphsmith` | Bitmap font glyph solver, negative-space shift compiler & lockfile auditor | `resource-pack` |
| `pluginscope` | Static plugin JAR packaging, Paper API compatibility & stack conflict auditor + MCP | `static-audit` |
| `serverdoctor` | Offline server log, config, JVM flags, GC, crash & Spark diagnostics + MCP | `diagnostics` |
| `foliascan` | Folia regionized multithreading bytecode taint-flow scanner + browser JAR scanner | `static-audit` |
| `rp-engine` | Resource pack build delivery, custom models, emotes & animations runtime engine | `resource-pack` |
| `texlab` | Pixel art Minecraft resource pack texture editor with AI MCP integration | `textures` |

Place downloaded release JARs in `~/.minecraftkit/tools/<tool>.jar` or set `<TOOL>_JAR` env vars for instant local execution via `mc_suite_orchestrate`.

## Built-In Pure-Python Turnkey MCP Engines (Zero External JARs Needed)

MinecraftKit also vendors pure-Python studio, bytecode audit, world patching, Spark decoding, and marketplace publishing engines directly under `scripts/studio_engines/`:

| MCP Tool | 1-Call Recipe |
|---|---|
| `mc_studio_generate_3d_asset` | `{"asset_id": "abyssal_sovereign_boss", "render_gifs": true}` or `{"action": "list"}` |
| `mc_studio_prompt_to_3d` | `{"prompt": "Ho ly chin duoi long trang tuyet", "max_rounds": 3, "export_geckolib": false}` |
| `mc_studio_voxel_sculpt_3d` | `{"action": "generate", "asset_id": "shrine_kitsune_mask_3dpixel"}` or `{"action": "carve_triview", "front_grid": [...], "side_grid": [...], "top_grid": [...], "palette_map": {...}}` |
| `mc_studio_judge_model` | `{"mode": "3d", "model_path": "model.bbmodel"}` or `{"mode": "2d", "sheet_path": "sprite.png"}` |
| `mc_studio_export_bb_plugin` | `{"action": "plugin", "out_dir": "dist"}` or `{"action": "both", "bbmodel_path": "model.bbmodel"}` |
| `mc_studio_render_blockbench_gifs` | `{"model_path": "model.bbmodel", "mode": "both", "clip": "attack"}` |
| `mc_studio_audit_3d_geometry` | `{"model_path": "model.bbmodel", "texture_path": "tex.png"}` |
| `mc_studio_generate_2d_or_ui_pack` | `{"mode": "sprite", "archetype": "sword", "theme": "solar_gold"}` or `{"mode": "ui_pack", "asset_id": "ornate_forge_chest_gui"}` |
| `mc_studio_compile_multiversion_pack` | `{"assets_dir": "/path/to/assets", "namespace": "omnisamp"}` |
| `mc_devtest_audit_plugin_jar` | `{"jar_path": "build/libs/Plugin.jar", "yaml_dir": "src/main/resources", "sarif_out": "audit.sarif"}` |
| `mc_world_patch_anvil_mca` | `{"region_path": "world/region/r.0.0.mca", "action": "patch", "replace_blocks": {"minecraft:dirt": "minecraft:stone"}, "dry_run": true}` |
| `mc_ops_diagnose_spark_binary` | `{"profile_path": "profile.sparkprofile", "top_hotspots": 15}` |
| `mc_publish_compile_bundle` | `{"markdown_path": "listing.md", "name": "MyPlugin", "version": "1.2.0", "out_dir": "dist/release"}` |

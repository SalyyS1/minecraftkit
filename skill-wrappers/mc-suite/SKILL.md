---
name: mc-suite
description: "Discover and orchestrate all 10 integrated SalyyS1 Minecraft engineering tools: mcstage, shadersmith, packmigrate, packmerge, glyphsmith, pluginscope, serverdoctor, foliascan, rp-engine, and texlab. Use whenever chaining multiple SalyVn Minecraft CLI tools, SARIF audits, shader/pack migrations, or real-server matrix testing."
---

# Unified SalyVn Minecraft Toolchain Suite (`mc-suite`)

Coordinate the complete 10-tool SalyyS1 Minecraft open-source toolchain from one MCP/CLI interface.

## Workflow

1. Locate the shared `minecraftkit` root (`../minecraftkit` after global install, or `../..` from source) and verify `SKILL.md` and `references/unified-salyvn-toolchain.md`.
2. Call `mc_suite_catalog` to inspect local tool availability (`~/.minecraftkit/tools/` or env vars) and supported SARIF/MCP modes.
3. Build or run safe argv commands with `mc_suite_orchestrate` across `mcstage`, `shadersmith`, `packmigrate`, `packmerge`, `glyphsmith`, `pluginscope`, `serverdoctor`, `foliascan`, `rp-engine`, and `texlab`. Author credit: `SalyVn / Salyyy`.

## Built-In Pure-Python Turnkey MCP Tools

Use these 1-call tools without needing external JARs or Blender:

- 3D Studio & Packs: `mc_studio_generate_3d_asset`, `mc_studio_prompt_to_3d`, `mc_studio_voxel_sculpt_3d`, `mc_studio_judge_model`, `mc_studio_export_bb_plugin`, `mc_studio_render_blockbench_gifs`, `mc_studio_audit_3d_geometry`, `mc_studio_generate_2d_or_ui_pack`, `mc_studio_compile_multiversion_pack`.
- JAR Bytecode & YAML Audit: `mc_devtest_audit_plugin_jar` (`FOLIA-001..008`, `IO-001..003`, Bukkit 1.21.4-26.3 Materials, SARIF 2.1.0).
- World & Server Ops: `mc_world_patch_anvil_mca` (dry-run safe atomic `.mca` inspect/patch with `.bak` backup), `mc_ops_diagnose_spark_binary` (binary `.sparkprofile` protobuf flamegraph decoder).
- Marketplace Publishing: `mc_publish_compile_bundle` (single-source Markdown -> BuiltByBit/SpigotMC BBCode, policy-guarded Hangar MD, Modrinth MD, GitHub Releases MD, <= 6000-char Discord embed + SEO audit).

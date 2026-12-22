---
name: mc-suite
description: "Choose, install and chain the SalyyS1 Minecraft command-line tools: glyphsmith (icon fonts), packmigrate (old CustomModelData packs), packmerge (merge packs), shadersmith (pack shaders), pluginscope (plugin jars), foliascan (Folia readiness), serverdoctor (server logs and configs), and the unreleased mcstage, texlab and rp-engine. Use only when one of these tools is named, or when SARIF or JSON output of several checks is wanted in one reproducible pipeline."
---

# SalyyS1 Tool Suite

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.

Seven of the ten tools are ready to download and work offline. Say plainly which ones are not.

## Workflow

1. Load `KIT/references/unified-salyvn-toolchain.md`. It has the job table, the commands that were run, and the known wrong or misleading results.
2. Record the exact Minecraft version, the input files and what the user wants at the end: a pack, a verdict, or a report.
3. Check which jars are present with `mc_suite_catalog`, or look in `~/.minecraftkit/tools/`. Ask before downloading. Pin version and SHA-256.
4. Run `<tool> <subcommand> --help` for the installed version before writing options. Never write them from memory.
5. Give each step an expected exit code and a text that must appear. Check the parts, merge once, then check the merged result.
6. Show the real output. Separate real problems from expected findings and from the false warnings listed in the reference.

## Scope

These tools read files; they do not prove behaviour. Send plugins on to `mc-qa` for a run on a real server, packs to `mc-pack` and shaders to `mc-shader` for the look in the game. Model and texture generators belong to `mc-model`.

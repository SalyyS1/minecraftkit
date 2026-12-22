---
name: mc-build
description: "Write, change, repair and publish a Minecraft server plugin from a plain wish: a command such as /home or /fly, daily reward, protection, coins, or a plugin somebody else or an AI wrote that has to work. Vietnamese: làm plugin, sửa plugin, điểm danh, gộp plugin. Paper, Purpur, Folia, Java or Kotlin, Gradle, plugin.yml, config files, databases (JDBC, Hikari, SQL), shading, tests, CI, checksums, releases on Modrinth, Hangar, SpigotMC and GitHub. Use when new behaviour needs its own code; settings of a finished plugin belong to mc-ops, boss and item files of the Mythic family to mc-mythic."
---

# Minecraft Plugin Build And Shipping

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.

Produce one tested jar for a stated server version, and publish exactly that file.

## Workflow

1. Write down the server and its version, Java level, language, storage, other required plugins and where it will be
   published. Look versions up; never write one from memory.
2. Load `KIT/references/plugin-build-and-shipping.md`. Then only what the task needs:
   - `references/kotlin-java-gradle.md`: build files, current versions, Kotlin, shading, NMS toolchain, CI;
   - `references/database-config-and-runtime.md`: config files, SQL, player data, threads, shutdown;
   - `references/release-publishing-checklist.md`: version numbers, checksums, marketplaces;
   - `references/core-platforms-and-versions.md`, `references/nms-and-mappings.md`,
     `references/resource-and-data-packs.md`: only for those subjects.
3. New project: copy `showcase/paper-plugin-template` when the source checkout has it, and build it once before you
   change anything. Existing project: keep its structure and build it first.
4. Write the feature. Keep rules free of Bukkit types and test them.
5. Build, list the content of the jar, start it on the real server version, and use it.
6. Publish that file with its SHA-256.

## Report

State the versions, what the jar contains, how each dependency reaches the server, the test results, the checksum, and
everything that is `UNVERIFIED`.

## Rules

- No passwords, tokens or player data in source, jar or log.
- Never redistribute Minecraft or server jars.
- `folia-supported: true` needs a test on Folia. A reload promise needs a reload test.
- Use `SalyVn / Salyyy` as author where a kit project asks for one.

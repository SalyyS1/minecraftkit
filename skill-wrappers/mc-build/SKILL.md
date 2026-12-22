---
name: mc-build
description: "Build, package, test, release, ship, or publish production Minecraft Java plugins with Gradle, Kotlin, Java, Paper, Purpur, Folia, plugin.yml, paper-plugin.yml, databases, YAML/JSON configuration, dependency shading/relocation, CI, SemVer, checksums, SBOMs, Hangar, Modrinth, SpigotMC, and GitHub Releases. Use whenever plugin build.gradle(.kts), Gradle Wrapper, toolchains, Kotlin/Java choice, Paper descriptors, JDBC/Hikari/SQL, migrations, runtime libraries, Shadow, paperweight, release automation, marketplace publishing, or production-readiness is mentioned."
---

# Minecraft Plugin Build And Shipping

Produce one tested jar for a stated server version, and publish exactly that file.

## Workflow

1. Write down the server and its version, Java level, language, storage, other required plugins and where it will be
   published. Look versions up; never write one from memory.
2. Locate the shared `minecraftkit` root: sibling `../minecraftkit` after install, or `../..` from this source wrapper.
   It must contain `SKILL.md` and `references/plugin-build-and-shipping.md`. If neither does, stop and name both paths.
3. Load `<minecraftkit-root>/references/plugin-build-and-shipping.md`. Then only what the task needs:
   - `references/kotlin-java-gradle.md`: build files, current versions, Kotlin, shading, NMS toolchain, CI;
   - `references/database-config-and-runtime.md`: config files, SQL, player data, threads, shutdown;
   - `references/release-publishing-checklist.md`: version numbers, checksums, marketplaces;
   - `references/core-platforms-and-versions.md`, `references/nms-and-mappings.md`,
     `references/resource-and-data-packs.md`: only for those subjects.
4. New project: copy `showcase/paper-plugin-template` when the source checkout has it, and build it once before you
   change anything. Existing project: keep its structure and build it first.
5. Write the feature. Keep rules free of Bukkit types and test them.
6. Build, list the content of the jar, start it on the real server version, and use it.
7. Publish that file with its SHA-256.

## Report

State the versions, what the jar contains, how each dependency reaches the server, the test results, the checksum, and
everything that is `UNVERIFIED`.

## Rules

- No passwords, tokens or player data in source, jar or log.
- Never redistribute Minecraft or server jars.
- `folia-supported: true` needs a test on Folia. A reload promise needs a reload test.
- Use `SalyVn / Salyyy` as author where a kit project asks for one.

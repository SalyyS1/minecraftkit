# Mod Development (Fabric and NeoForge)

Use this reference when the task is a **mod** (it runs inside the game or server through a mod loader), not a Paper/Folia plugin. It covers the version facts that change with each release, and the three MCP tools that resolve, scaffold and inspect mod projects.

## Tools

| Tool | What it does | Network |
|------|--------------|---------|
| `mc_mod_resolve_toolchain` | Java, Fabric Loader, Loom plugin id and version, Fabric API, Yarn availability, NeoForge build, ModDevGradle, Parchment, and the Gradle wrapper of the official template for one Minecraft version. Every value carries `source: live` or `source: pinned` plus its URL. | Live by default; `offline: true` uses the pinned snapshot |
| `mc_mod_generate_scaffold` | A minimal project modelled on the official template: Gradle files, wrapper properties, `fabric.mod.json` or `neoforge.mods.toml`, common and client entrypoints, optional mixin configs, and a CI workflow. It writes to `output_dir` only when given, and refuses to overwrite unless `overwrite: true`. | Same as above |
| `mc_mod_inspect_jar` | Static checks on a built jar: metadata validity, missing referenced files, mixin config problems, client-class references reachable from common code, bytecode newer than the game's Java, and optionally mixin targets against a Minecraft jar. | None |

Scripts: `scripts/mod_toolchain_versions.py`, `scripts/mod_project_scaffold.py`, `scripts/mod_jar_inspector.py`, `scripts/mod_classfile_scan.py`, `scripts/mod_dev_tools.py`.

Supported scaffold targets are Fabric on Minecraft 1.20.1 and later, and NeoForge on 1.21.1 and later. NeoForge 1.21.1 is the first MDK whose client class uses `@Mod(dist = Dist.CLIENT)`. Forge has no scaffold. The inspector recognises a Forge `META-INF/mods.toml` and validates the shared fields.

## Version facts (verified 2026-12-03)

| Fact | Value | Source |
|------|-------|--------|
| First unobfuscated release | 26.1. Mods from 1.21.11 or earlier need at least a recompile. Yarn is no longer officially supported. | Fabric blog, "Fabric for Minecraft 26.1" (2026-03-14) |
| Loom plugin for 26.1+ | `net.fabricmc.fabric-loom`, which does not remap. Use `implementation` / `compileOnly` instead of `modImplementation` / `modCompileOnly`, and `jar` instead of `remapJar`. | Same post |
| Loom plugin for 1.21.11 and earlier | `net.fabricmc.fabric-loom-remap` with `mappings loom.officialMojangMappings()` | `FabricMC/fabric-example-mod` branch `1.21.11` (commit `8272aad`) |
| Fabric `fabric` mod id | Removed in 26.1. Depend on `fabric-api`. | Fabric 26.1 post |
| Gradle JVM for 26.1+ | Java 25. IntelliJ IDEA 2025.3+ is required for mixins. | Fabric 26.1 post |
| Java per Minecraft version | 26.1 / 26.2 / 26.3 = 25; 1.20.5 to 1.21.11 = 21; 1.18 to 1.20.4 = 17; 1.17.1 = 16; 1.16.5 = 8 (sampled: 26.1, 26.1.2, 26.2, 26.3, 1.21.11, 1.20.5, 1.20.4, 1.18, 1.17.1, 1.16.5) | Mojang piston-meta `javaVersion.majorVersion` |
| Latest stable at check time | Fabric Loader 0.20.1, Loom 1.19.7, Fabric API 0.168.0+26.3, NeoForge 26.3.0.119, ModDevGradle 2.0.149 | meta.fabricmc.net, maven.fabricmc.net, maven.neoforged.net |
| Template Gradle wrappers | Fabric example mod: 9.8.2. NeoForge MDK 26.3: 9.2.1. | Template `gradle-wrapper.properties` files |
| NeoForge version scheme | `21.1.x` for 1.21.1, `21.11.x` for 1.21.11, `26.3.0.x` for 26.3, `26.1.2.x` for 26.1.2 | `neoforge` `maven-metadata.xml` |
| Fabric mod id | `^[a-z][a-z0-9-_]{1,63}$` | fabric.mod.json spec (wiki.fabricmc.net) |
| NeoForge mod id | Lowercase letters, digits and `_`, 2 to 64 characters | NeoForge docs, "Mod Files" |
| NeoForge dependency `type` | `required` (default), `optional`, `incompatible`, `discouraged`. Forge's `mandatory` is not read. | NeoForge docs, "Mod Files" |

Values in the "latest stable" row go stale. The tools fetch them live, and the dated snapshot inside `mod_toolchain_versions.PINNED` is only a fallback.

## What the inspector reports

- **error**: the mod fails to load or crashes. Examples: a missing core entrypoint class, a missing mixin config or mixin class, a mixin *class* referenced directly from ordinary code, an invalid mod id or dependency field, bytecode newer than the Minecraft version's Java, and (with `minecraft_jar`) a mixin target class or injector method that does not exist.
- **warning**: likely wrong; review it. Examples: a common mixin config targeting `net.minecraft.client.*`, a class reachable from a common entrypoint that references `net.minecraft.client` / `com.mojang.blaze3d`, non-strict JSON, and Forge's `mandatory` key in a NeoForge file.
- **info**: harmless today. Examples: a declared refmap that is absent, unlisted `@Mixin` classes, and a dependency on `fabric` in a pre-26.1 mod.

The inspector was calibrated against 53 real jars (49 from a Fabric 1.21.11 client modpack, plus 4 NeoForge/Forge/Fabric 1.21.1-era mods). Checks that fired on working mods were downgraded: Accessor interfaces are legitimately cast to, lenient Gson accepts trailing commas, many mods ship without refmaps, and mixin plugins add mixins dynamically.

Limits: side safety is a static reference walk. A flagged path is fine if it only runs on the physical client, and reflection or string class names are invisible to it. Mixin target checks are only meaningful for unobfuscated 26.1+ jars, where runtime names equal source names. For an obfuscated jar the inspector reports `targets.obfuscated_jar` and skips the check.

## Verification checklist

1. Run `mc_mod_resolve_toolchain` online before generating a project, and treat `resolution: pinned` as "re-check before release".
2. Build with the template's Gradle version on the JDK in `java.value`.
3. Run `mc_mod_inspect_jar` on `build/libs/*.jar`. Pass `minecraft_jar` for 26.1+ targets.
4. Start a dedicated server with the jar. Static side-safety checks do not replace a real server boot.

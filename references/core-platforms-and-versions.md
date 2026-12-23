# Core Platforms And Versions

Use this with `mc:core`: which platform, which version, which API, and how to keep one feature working on several.
Public APIs of other plugins and libraries by topic: [ecosystem API atlas](../docs/minecraft-ecosystem-api-atlas.md).
The complete example is `showcase/core` in the source repository (SeasonCore): one logic module, one Paper and Folia plugin, one Fabric mod.

## Choose the platform

| You need | Choose | Know before you start |
|---|---|---|
| Plugin for a survival, minigame or network server | **Paper** | plugins for Bukkit and Spigot run here too; not the other way round |
| Hundreds of players spread over one large world | **Folia** | no main thread; most existing plugins do not run |
| More server options on top of Paper | **Purpur** | build and test against Paper, then check on Purpur |
| New blocks, items, dimensions in code | **Fabric** or **NeoForge** | players need the mod for new content |
| Server-side change for vanilla clients with mod-level access | **Fabric** server mod | no Bukkit API, no Bukkit plugins |
| Lobby, queue, server switching | **Velocity** | has no world; use modern forwarding and firewall the backends |
| A game that is not vanilla Minecraft at all: rounds, own combat, one world per match | **Minestom** ([guide](minestom.md)) | a library, your program is the server; no plugins, no data pack functions, no vanilla mechanics; Java 25 also for 1.21.11 |
| Only recipes, loot, structures, dimensions, dialogs | **data pack** | no code, runs on Paper, Purpur, Fabric, NeoForge and the vanilla server; not on Velocity or Minestom, and on Folia only partly: it switches off `function`, `scoreboard`, `tag`, `trigger`, `schedule`, `team`, `data` and `bossbar`, so what MCKit makes does not run there ([Folia FAQ](https://docs.papermc.io/folia/faq)) |

Forge and NeoForge are different platforms since 1.20.2: mods for one do not load on the other. Sponge exists for its own API and
plugins. Do not choose a platform because it is popular; choose it because the feature needs its API.

## Choose the API layer

Public API first, then a maintained library, then packets, then server internals ([NMS](nms-and-mappings.md)). Each step down
costs one more thing to repair at every Minecraft update. Write down which step you took and why.

## Versions

Minecraft changed its numbering: after 1.21.11 comes 26.1. Do not sort versions as decimals or as plain text, and do not test with
`startsWith("1.")`. Compare with a list of exact versions that you ran, or use the order of
[Mojang's manifest](https://piston-meta.mojang.com/mc/game/version_manifest_v2.json).

| Minecraft | Java | Paper API artifact | Names in Mojang's jar |
|---|---|---|---|
| 1.20.5 to 1.21.11 | 21 | `1.21.11-R0.1-SNAPSHOT` | obfuscated |
| 26.1 and later | 25 | `26.3.build.277-stable` | readable |

Ask the feeds, not a blog post:

```bash
curl -s https://fill.papermc.io/v3/projects/folia                                   # versions of a PaperMC project
curl -s https://fill.papermc.io/v3/projects/paper/versions/1.21.11/builds/latest    # channel, sha256 and url
curl -s https://meta.fabricmc.net/v2/versions/loader/1.21.11                        # Fabric loader for one version
```

The kit also bundles `data/minecraft-version-catalog.json`, an ordered offline copy with its date inside.
A build with the channel `ALPHA` or `BETA` is not for a live server.

Say precisely what you know: *exists* (there is a download), *compiles*, *starts*, *tested* (you used the feature), *supported*
(the project promises it). One does not imply the next.

## One feature, several platforms

```text
logic/    plain Java. No Minecraft import. All rules, all files, all tests.
paper/    events, commands, boss bar, scheduler. No rules.
fabric/   the same shell for Fabric.
```

The test for a good cut: `logic` compiles without any Minecraft dependency, and a platform module contains nothing you would want to
unit-test. SeasonCore asks the logic for a `Moment` (season, progress, time left) and only draws it.

- Give time to the logic as a parameter (`at(long now)`). Then tests need no waiting and no mocking.
- Make shared state immutable and replace it as a whole. The same class is then safe on Paper, Folia and Fabric.
- Copy the logic classes into each jar: `from(project(":logic").sourceSets.main.get().output)`.
- On Fabric 1.21.11 ship the result of `remapJar`, not of `jar`.

## Schedulers

| Work | Paper | Folia | Fabric |
|---|---|---|---|
| Timer that touches no world | `getGlobalRegionScheduler()` | the same call | `ServerTickEvents.END_SERVER_TICK` |
| Blocks at a place | `getRegionScheduler()` or `BukkitScheduler` | `getRegionScheduler()` | server thread |
| An entity or player | `entity.getScheduler()` | the same call | server thread |
| Files, network, database | `getAsyncScheduler()` | the same call | your own executor, then `server.execute(...)` |

The first column works on both Paper and Folia, so a new plugin can use it from the start. The run methods of `BukkitScheduler` throw
`UnsupportedOperationException` on Folia.

`folia-supported: true` is only a flag that lets the plugin load. It checks nothing. Before you set it:

1. No `BukkitScheduler`, no `teleport` without `Async`, no scoreboard API.
2. Every world or entity access runs on the scheduler that owns it.
3. Fields used by events of several players are immutable, `volatile` or concurrent: two players can run your event handler at
   the same moment.
4. You started it on Folia and used the feature.

## Matrix for SeasonCore: only what was run

| Server | Java | Compiled | Started | `/season`, `/season set` | Boss bar in the vanilla 1.21.11 client |
|---|---|---|---|---|---|
| Paper 1.21.11 build 133 | 21 | yes | yes | yes | yes |
| Folia 1.21.11 build 14 | 21 | same jar | yes | yes | yes |
| Fabric 1.21.11, loader 0.20.1, API 0.141.7 | 21 | yes | yes | yes | yes |
| Paper 26.3 build 277 | 25 | no, 1.21.11 jar | yes | from the console | not looked at |
| Paper 26.2 build 135 | 25 | no, 1.21.11 jar | yes | from the console | not looked at |
| Purpur, NeoForge, Forge, Sponge | | not run | | | |

Minestom is not in this table because SeasonCore was not ported to it. What was run there is in the [Minestom guide](minestom.md).

The Folia test covers one player and commands from the console. It is not a load test.

## Pitfalls

- **Loom wants a newer Java than the game.** Fabric Loom 1.20 refuses to run in a Gradle on Java 21, although Minecraft 1.21.11
  needs only Java 21. Put `toolchainVersion=25` into `gradle/gradle-daemon-jvm.properties` and keep the compile toolchain at 21.
- **Two Loom plugins.** For obfuscated versions up to 1.21.11 use the id `net.fabricmc.fabric-loom-remap`.
- **Old permission code.** In 1.21.11 `source.hasPermission(2)` is gone from Mojang's classes. Use
  `requires(Commands.hasPermission(Commands.LEVEL_GAMEMASTERS))`.
- **Boss bar colours.** There are seven fixed ones. Put the exact colour into the text.

## Answer template

State: Minecraft version, platform and build, Java, API artifact, scheduler that owns the work, client requirement, what was compiled,
what was started, what was only read, and what happens on an unknown version.

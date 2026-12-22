# Plugin Build And Shipping

How to structure, describe, check and release a Paper plugin. Load this first for any build task, then:

- [Kotlin, Java, and Gradle](kotlin-java-gradle.md): build files, versions, shading, NMS toolchain
- [Database, configuration, and runtime](database-config-and-runtime.md): config files, SQL, threads, shutdown
- [Release and publishing checklist](release-publishing-checklist.md): versions, CI, marketplaces
- [Plugin engineering handbook](../docs/plugin-engineering-handbook.md): the same decisions for a large or long-lived plugin

A complete project that follows this page: `showcase/paper-plugin-template` (one module) and `showcase/rpg`
(four modules, two plugins). Start from the template instead of typing a build file from memory.

Versions and platform facts below were checked in December 2026. Check again before you copy a number into a new project.

## Contents

- [Decide first](#decide-first)
- [Descriptor](#descriptor)
- [Modules](#modules)
- [Dependencies at runtime](#dependencies-at-runtime)
- [Threads: Paper and Folia](#threads-paper-and-folia)
- [Lifecycle and reload](#lifecycle-and-reload)
- [Optional link to another plugin](#optional-link-to-another-plugin)
- [Pitfalls](#pitfalls)
- [Before release](#before-release)

## Decide First

Write these down. Ask or look them up; do not guess a version.

| Question | Default when nobody cares |
|---|---|
| Which exact server and version? | the version the owner runs |
| Java level | 1.21.11: Java 21. Paper 26.1 and later: Java 25 |
| `plugin.yml` or `paper-plugin.yml` | see the next table |
| Java or Kotlin | Java, unless the team writes Kotlin |
| Storage | YAML for settings, SQLite for player data on one server, MySQL or PostgreSQL for a network |
| Which jars must be on the server | none |
| Reload | config only; new jars need a restart |
| Author in the metadata | `SalyVn / Salyyy` for kit projects |

Mark an unknown target as `UNVERIFIED` in your answer.

## Descriptor

| | `plugin.yml` | `paper-plugin.yml` |
|---|---|---|
| Runs on | Bukkit, Spigot, Paper, forks | Paper and forks |
| Commands | `commands:` section or Brigadier in code | Brigadier in code only |
| Other plugins' classes | visible to everyone | only with a declared dependency and `join-classpath: true` |
| Libraries | `libraries:` from Maven Central | a `PluginLoader` class |
| Before the server starts | nothing | a bootstrapper: registries, data packs |
| Status | stable | documented as experimental |

Choose `plugin.yml` for the widest support. Choose `paper-plugin.yml` for a Paper-only plugin that wants isolation or a
bootstrapper. Do not ship both unless you test both.

```yaml
name: ExamplePlugin
version: '${version}'
main: dev.salyvn.example.ExamplePlugin
api-version: '${paperDescriptorApiVersion}'
authors: [SalyVn, Salyyy]
```

- Fill the placeholders in `processResources`, so the version exists in one place.
- `api-version` is the oldest server that loads the plugin. It is not the Maven version: `1.21.11` against
  `1.21.11-R0.1-SNAPSHOT`, or `26.3` against `26.3.build.277-stable`. A plugin that says `1.21.11` does not load on 1.21.10.
- Add `folia-supported: true` only after a test on Folia. Without it Folia refuses the plugin, which is the safe result.

## Modules

Start with one. Add a module only for one of these reasons:

- another plugin compiles against it (`-api`: small interfaces, events, no implementation);
- two plugins share code (`common`, copied into both jars);
- it depends on server internals (one module for each exact version, see [NMS and mappings](nms-and-mappings.md)).

Inside a module, keep rules free of Bukkit types: damage, cooldowns, quest state, config checks. Those classes need no
server in a test. Give them numbers and a clock; let a thin class next to them touch the world.

## Dependencies At Runtime

A Gradle scope is not a delivery plan. Decide where each class comes from on the server.

| Dependency | Scope | At runtime |
|---|---|---|
| Paper API | `compileOnly` | the server. It must not be in your jar |
| SQLite driver, MySQL Connector/J | none, or `testRuntimeOnly` | Paper ships both (1.21.11: sqlite-jdbc 3.49.1.0, mysql-connector-j 9.2.0) |
| Another plugin's API | `compileOnly` | that plugin, plus a dependency in the descriptor |
| Your own shared module | `implementation` | copied into the jar |
| Any other library, for example HikariCP | `implementation` | `libraries:` / plugin loader, or shaded and relocated |

A normal `jar` task embeds nothing. `implementation` alone means `NoClassDefFoundError` on the server.
Keep the licence notices of everything you ship.

## Threads: Paper And Folia

| What you touch | Scheduler |
|---|---|
| an entity or player | `entity.getScheduler()`; it follows the entity and stops when it is removed |
| blocks or a place | `server.getRegionScheduler()` |
| time, weather, a server-wide timer | `server.getGlobalRegionScheduler()` |
| files, SQL, HTTP | `server.getAsyncScheduler()` or your own thread |

These work on Paper too, where the first three run on the main thread. Use them from the start and hide them behind one
small class. That makes a later Folia port possible; it does not prove it. Known trap: the Folia README lists the
**whole scoreboard API** as broken, so a sidebar plugin needs packets there.

Never touch the world from an async callback. Take the UUID out, do the slow work, come back through the entity
scheduler, and check that the player is still there.

## Lifecycle And Reload

- **Enable**: read and check the config, open storage, then register commands, listeners and services. When something
  required fails, log one clear line and disable the plugin.
- **Reload**: read all files into a new object. Any mistake: report every problem and keep the old object. All good:
  stop the running parts and start them from the new object.
- **Disable**: cancel timers, remove your entities, save, wait a limited time for the save, close files.

One pattern covers all three. Put everything that was built from the config into one record, for example `Game`.
`start(config)` creates it, `stop()` ends it, reload is `stop()` plus `start(newConfig)`. No part can keep an old value.
Never call `onDisable()` or `onEnable()` yourself. A new jar always needs a server restart.

## Optional Link To Another Plugin

1. The other plugin registers an interface with `ServicesManager`. The interface is in its `-api` module.
2. You compile against that module with `compileOnly`.
3. Descriptor of a Paper plugin:

   ```yaml
   dependencies:
     server:
       SeasonBlades: {load: BEFORE, required: false, join-classpath: true}
   ```

4. Put every line that names the foreign classes into one class. Create that class only when
   `isPluginEnabled("SeasonBlades")` is true. Otherwise Java throws `NoClassDefFoundError`.
5. Ask `ServicesManager` for the service on every use. A reload of the other plugin replaces the object.

## Pitfalls

| Symptom | Cause and fix |
|---|---|
| `NoClassDefFoundError` for your own module | it was not copied into the jar; list the jar's content after each build change |
| `NoClassDefFoundError` for an optional plugin | see step 4 above |
| Entities stay after disable | a scheduled clean-up never runs once the plugin is disabled; remove them directly in `onDisable`, passengers too |
| Player data is reset | loading failed and a new empty profile was saved over the old one; on failure switch the feature off and save nothing |
| A setting seems ignored | a listener kept the old config object after a reload |
| `reloadConfig()` hides a broken file | it logs and continues with defaults; read with `YamlConfiguration.load`, which throws |

## Before Release

1. `./gradlew clean build` has no warning and all tests pass.
2. List the jar: one descriptor with the right version, your packages, nothing from Paper, no local config or key.
3. Start the jar on a clean server, and on a copy of an old data folder.
4. Try each command as player, console and player without permission.
5. Break the config, reload, and see a useful message.
6. Stop the server and look for errors, threads that hang, and entities that remain after the next start.
7. Fight, trade or whatever the plugin does for ten minutes with the entity count and `/mspt` in view.
8. Publish the file you tested, with its SHA-256. Do not build again for each marketplace.

Sources: [plugin.yml](https://docs.papermc.io/paper/dev/plugin-yml/),
[Paper plugins](https://docs.papermc.io/paper/dev/getting-started/paper-plugins/),
[project setup](https://docs.papermc.io/paper/dev/project-setup/),
[Folia support](https://docs.papermc.io/paper/dev/folia-support/), [Folia README](https://github.com/PaperMC/Folia).

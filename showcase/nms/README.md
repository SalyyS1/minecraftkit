# NmsBridge

One player sees the grass, leaves and water of another season. For everybody else nothing changes, and the world keeps its
biome. Paper has no API for this, so the plugin has to use server internals. The point of this project is how it does that:
one interface, one module per Minecraft version, a check at startup and a fallback.

| Server | Result |
|---|---|
| Minecraft 1.21.11, Java 21 | `v1_21_11` module |
| Minecraft 26.3, Java 25 | `v26_3` module |
| anything else | the plugin starts, says that colours are off, and only the season weather works |

## Install

1. Copy `NmsBridge-1.0.0.jar` into the `plugins` folder and start the server.
2. The log says which implementation is used.
3. In the game, type `/tint winter`.

| Command | What it does |
|---|---|
| `/tint spring`, `summer`, `autumn`, `winter` | colours the land around you, for you alone; winter also brings snowfall |
| `/tint off` | the real colours again |
| `/tint info` | shows the implementation in use |

Permission: `nmsbridge.use`, on for everybody. With the Four Seasons map pack its own biomes are used, otherwise cherry grove, jungle,
wooded badlands and snowy plains.

## Project layout

| Module | Content |
|---|---|
| `api` | `BiomeTinter`, the interface. No server class in any signature |
| `v1_21_11`, `v26_3` | the implementations, each compiled against its own Paper development bundle |
| `plugin` | commands, events, version table, fallback. It cannot import a server class, because none is on its classpath |

At startup `TinterLoader` looks up the exact Minecraft version, loads that class by name and calls `selfTest()`, which writes a biome
packet and reads it back. If anything does not fit, the log gets one clear message and the fallback takes over.

The two implementations have the same source today. They are separate because the classes around them do change: `ChunkPos` has
fields `x` and `z` in 1.21.11 and is a record with `x()` and `z()` in 26.3.

## Add a version

1. Copy a `v...` folder, rename the package, set the development bundle and the Java version.
2. Add the module to `settings.gradle.kts` and to `bundled` in `plugin/build.gradle.kts`.
3. Add the exact version to `AdapterTable` and to `AdapterTableTest`.
4. Start that server and run `/tint info`.

## Build

```
./gradlew build
```

You need JDK 21 and JDK 25 installed. The first build downloads two development bundles and takes several minutes. The plugin is written
to `artifacts/`. Server files stay in the Gradle cache; do not publish them.

## Tested

- Paper 1.21.11 build 133 with the vanilla client: show, change, turn off. The pictures come from that game.
- Paper 26.3 build 277 on Java 25: the plugin starts, picks the 26.3 module and passes the self-test.
- Paper 26.2 build 135, which is not in the version table: the plugin stays up and reports the fallback.
- Both modules are compiled against the official Paper development bundles.

## Limits

- On 26.3 the colours were not looked at with a game client.
- Only blocks that take the biome colour change: grass, water, oak and similar leaves. Cherry leaves and moss stay.
- Every new Minecraft version needs its own module.

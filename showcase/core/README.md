# SeasonCore

A season clock for the whole server: a boss bar shows the season and the time that is left, `/season` tells it in chat.
The same feature runs on Paper, Folia and Fabric, built from one shared module.

| File | Server |
|---|---|
| `SeasonCore-paper-1.0.0.jar` | Paper and Folia 1.21.11, in `plugins` |
| `SeasonCore-fabric-1.0.0.jar` | Fabric 1.21.11 with Fabric API, in `mods`. Players need no mod |

## Use

| Command | What it does |
|---|---|
| `/season` | season and time left |
| `/season set winter` | starts that season now (operators, or permission `seasoncore.set` on Paper) |

A season lasts 20 minutes. To change that, stop the server and edit `season-length-seconds` in `plugins/SeasonCore/clock.properties`
(Paper) or `config/seasoncore/clock.properties` (Fabric). The clock follows real time, so it also moves while the server is off.

## Project layout

| Module | Content |
|---|---|
| `logic` | seasons, clock, file. Plain Java without any Minecraft class, with all tests |
| `paper` | boss bar, command and join event for Paper and Folia |
| `fabric` | the same for Fabric |

The clock gets the current time as a parameter and never changes: `/season set` replaces it with a new one. So the tests need no
waiting, and on Folia any region may read it.

Folia has no main thread. The timer runs on the global region, the file is written by the async scheduler, and no world or entity is
touched. The same calls exist on Paper, so one jar serves both.

## Build

```
./gradlew build
```

Gradle itself must run on Java 25, because Fabric Loom asks for it; the code is compiled for Java 21. Both jars are written to `artifacts/`.

## Tested

- Paper 1.21.11 build 133, Folia 1.21.11 build 14 and Fabric 1.21.11 (loader 0.20.1, Fabric API 0.141.7): start, /season, /season set, boss bar in the vanilla client.
- The 1.21.11 plugin also starts on Paper 26.3 build 277 and answers /season from the console.
- 8 unit tests for clock and file.

## Limits

- Folia was tested with one player, not under load.
- The clock follows real time, not the time of day in the world.
- NeoForge, Forge, Sponge and Purpur were not tried.

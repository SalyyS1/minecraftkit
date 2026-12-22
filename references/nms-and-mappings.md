# NMS And Mappings

Use this with `mc:nms`. NMS means the server's own classes (`net.minecraft.*`, `org.bukkit.craftbukkit.*`).
They have no compatibility promise. This guide shows how to use them for one feature without letting them
leak into the rest of the plugin. The complete example is `showcase/nms` in the source repository (NmsBridge).

## First: does the API really lack it?

Check the API jar of the exact version, not memory. Search the class list and the method list:

```bash
unzip -l paper-api-1.21.11-*.jar | grep -i biome
javap -cp paper-api-1.21.11-*.jar org.bukkit.entity.Player | grep -i send
```

Things people still reach for NMS for, checked against the Paper 1.21.11 API:

| Wish | Needs NMS? | Use |
|---|---|---|
| Custom mob goal, pet that follows or orbits | no | `Bukkit.getMobGoals()`, `com.destroystokyo.paper.entity.ai.Goal` |
| Fake blocks for one player | no | `Player.sendMultiBlockChange` |
| Holograms for one player | no | display entity, `setVisibleByDefault(false)`, `Player.showEntity` |
| Hurt tilt, fake equipment, fake potion effect | no | `sendHurtAnimation`, `sendEquipmentChange`, `sendPotionEffectChange` |
| Weather or time for one player | no | `setPlayerWeather`, `setPlayerTime` |
| Biome colours for one player | yes | `ClientboundChunksBiomesPacket` |
| Glow outline for one player | yes | entity metadata packet, see [packets](packets-and-protocols.md) |
| Names and sizes of packets on the wire | yes | Netty handler, see [packets](packets-and-protocols.md) |

If a public API exists, stop here and use it.

## Names: which mapping, where

| Minecraft | Names in Mojang's jar | Names a Paper server runs with | Java |
|---|---|---|---|
| up to 1.20.4 | obfuscated | Spigot names, `craftbukkit.v1_20_R3` packages | 17 |
| 1.20.5 to 1.21.11 | obfuscated | Mojang names, no version in the CraftBukkit package | 21 |
| 26.1 and later | Mojang names, nothing to map | the same | 25 |

- "R7" in `v1_21_R7` is a Spigot package name. On Paper 1.21.11 that package does not exist: import
  `org.bukkit.craftbukkit.entity.CraftPlayer`, and choose the implementation by Minecraft version.
- Fabric 1.21.11 runs intermediary names, so Loom remaps the mod jar (`net.fabricmc.fabric-loom-remap`).
- Mojang's announcement: [removing obfuscation](https://www.minecraft.net/en-us/article/removing-obfuscation-in-java-edition).

## Project layout

```text
api/        interface and small records. No server class in any signature.
v1_21_11/   implementation, compiled against the 1.21.11 dev bundle, Java 21
v26_3/      implementation, compiled against the 26.3 dev bundle, Java 25
plugin/     commands, listeners, version choice, fallback. Compiles against api and paper-api only.
```

Because `plugin` does not have the server on its compile classpath, nobody can import a server class there by
accident. One jar contains all modules. Java 25 class files inside it do no harm on a Java 21 server as long as
nothing loads them.

```kotlin
// v1_21_11/build.gradle.kts
plugins { id("io.papermc.paperweight.userdev") }          // 2.0.0-beta.24, version set once in the root project
java.toolchain.languageVersion = JavaLanguageVersion.of(21)
dependencies {
    paperweight.paperDevBundle("1.21.11-R0.1-SNAPSHOT")   // 26.x: "26.3.build.277-stable" and Java 25
    implementation(project(":api"))
}
```

```kotlin
// plugin/build.gradle.kts
tasks.jar { manifest.attributes("paperweight-mappings-namespace" to "mojang") }
```

Do not run `reobfJar` for a Paper plugin on 1.20.5 or later; Paper runs Mojang names. `reobfJar` is only for Spigot.

### Setup on a small machine

The first setup also decompiles Minecraft so that an IDE can show sources. That needs several gigabytes. Skip it:

```properties
# gradle.properties
paperweight.experimental.genSources=false
```

It is an experimental switch of paperweight 2.0.0-beta, found in the plugin itself. CI skips the step without it.

## Choosing the implementation

```java
private static final Map<String, String> CLASSES = Map.of(
        "1.21.11", PACKAGE + "v1_21_11.PacketBiomeTinter",
        "26.3", PACKAGE + "v26_3.PacketBiomeTinter");
```

```java
try {
    BiomeTinter tinter = (BiomeTinter) Class.forName(className).getDeclaredConstructor().newInstance();
    tinter.selfTest();
    return tinter;
} catch (ReflectiveOperationException | LinkageError | RuntimeException problem) {
    log.error("The implementation for Minecraft {} does not fit this server build ...", version, problem);
    return new NoTinter();
}
```

Rules that make this safe:

1. **Exact versions only.** `Bukkit.getMinecraftVersion()` is the key. "Nearest version" loads code nobody tested.
2. **Load by name.** `new v26_3.PacketBiomeTinter()` in the plugin class would link it on every server.
3. **Catch `LinkageError`,** not only exceptions. A changed method shows up as `NoSuchMethodError`, which is an `Error`.
   Do not catch `Throwable`: that hides `OutOfMemoryError` too.
4. **Self-test at startup.** Java links methods late, so a class can load well and fail on first use in front of players.
   Run the real code path once without a player: encode a section, decode it, compare.
5. **An honest fallback.** It reports `works() == false`; commands say that the feature is missing on this version.

## Worked example: another biome for one player

`ClientboundChunksBiomesPacket` is what `/fillbiome` sends. A record of chunk position and bytes; the bytes are one
biome palette (4 x 4 x 4 cells) per section, bottom to top, without any header.

```java
PalettedContainer<Holder<Biome>> section = level.palettedContainerFactory().createForBiomes();
// set all 64 cells to the wanted biome, then:
for (int i = 0; i < level.getSectionsCount(); i++) {
    section.write(wire, null, i);              // Paper's overload; the other arguments belong to Anti-Xray
}
player.connection.send(new ClientboundChunksBiomesPacket(List.of(new ChunkBiomeData(chunk.getPos(), bytes))));
```

- The biome must be in the synchronised registry of this client, otherwise it is disconnected. Look it up in the server registry; never invent an id.
- Undo with `ClientboundChunksBiomesPacket.forChunks(realChunks)`.
- A chunk that is sent again carries its real biome. Listen to `PlayerChunkLoadEvent` and send yours after it.
- The client redraws every chunk it gets, so spread them: NmsBridge sends 4 per tick, nearest first.
- With `setPlayerWeather(DOWNFALL)`, a cold biome turns that rain into snow, again for this player only.

## 1.21.11 compared with 26.3

Read from both dev bundles with `javap` and compiled against both:

| Item | 1.21.11 | 26.3 |
|---|---|---|
| Dev bundle version | `1.21.11-R0.1-SNAPSHOT` | `26.3.build.277-stable` |
| Java | 21 (class file 65) | 25 (class file 69) |
| `ChunkPos` | class with public fields `x`, `z` | record: `x()`, `z()`; the constructor from `long` is gone |
| `ChunkBiomeData`, `PalettedContainerFactory`, `getChunkIfLoaded` | present | same signatures |
| `Identifier` (formerly `ResourceLocation`) | new name already | same |

The two NmsBridge implementations have the same source today. They stay separate modules because each is compiled
against its own server, and the next change (such as `pos.x` becoming `pos.x()`) then breaks one module at build time
instead of every server at run time.

## Pitfalls

- **NMS that nobody needed.** The first idea for this example was a pet with its own goal. Paper has had an API for that for years.
- **Setup that never ends.** On a machine with 6 GB of memory the decompile step failed after 6 minutes. With
  `genSources=false` the 1.21.11 setup finished. Allow time for the first download and patch step of every version.
- **Setup that did not run.** `gradlew :v1_21_11:dependencies` downloads only the dependency list. Use `paperweightUserdevSetup` or compile.
- **"Nothing happens" with biome colours.** Only tinted blocks change: grass, water, oak and similar leaves. Cherry leaves and moss
  have fixed colours. Test on a scene with oak trees.
- **A command that refuses `/execute as`.** Check the executor in `executes`, not in `requires`.

## Test recipe

1. Unit tests in `plugin`: unknown version gives the fallback; a class that cannot link gives the fallback; every class
   name in the table has a source file. None of these needs a server.
2. Start each exact server build you list. The log must show the chosen implementation. Run the info command by RCON.
3. On one version, look at it with a real client: show, walk to new chunks, turn off, change world, quit, stop the server.
4. Start one server version that is not in the table and check that the plugin stays up without the feature.

## Legal limits

Do not commit or publish Mojang jars, Paper jars, dev bundles, decompiled sources or mapping files. paperweight keeps
them in the Gradle cache; keep that out of archives. A plugin jar contains only your classes.
[Paper's userdev guide](https://docs.papermc.io/paper/dev/userdev/) describes the supported workflow.

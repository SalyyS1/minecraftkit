# Minestom

Use this with `mc:core` when the server *is* the game: a minigame, a lobby, a parkour, a tycoon, a custom combat arena.
Tested with Minestom `2026.05.17-1.21.11`; what was only read in the source is marked *(read)*. The complete example is `showcase/minestom` in the
source repository (Petal Rush): map, packs, skinned dialog, shader effects, a fox with path finding, tests, one runnable jar.

## What it is

A Java library that speaks the Minecraft protocol. You write a `main` method, and that program is the server. There is no Mojang code in it,
no Paper, no world folder, no `server.properties`. Players use the normal client.

| Comes with it | You write it or add a library |
|---|---|
| Login (Mojang, Velocity, BungeeCord), chat, tab list, skins of real accounts | permissions, operators, bans, every command, also `/stop` and the console |
| Instances (worlds made in code), chunks, light with `LightingChunk` | world generation beyond simple fills, saving at intervals |
| Entities with position, gravity, collision, metadata, displays | mob behaviour; there are simple goals and a ground, water and flying path finder |
| Attack, use, click and move *events* | what they do: damage, knockback, cooldowns, death, fall damage, hunger |
| Digging and placing a block | drops, tools, doors, stairs that turn, connected fences, water flow, redstone |
| Items with all data components, inventories, boss bar, sidebar, titles, dialogs, resource packs | crafting, loot, furnaces, chests that open, enchantment effects |

- Bukkit, Paper and Fabric plugins do not run. **Data packs do not run:** no functions, no `/trigger`, no advancement rewards, no loot tables, no
  scoreboard logic. The JSON of dialogs, biomes and dimension types can be read (see Recipes); functions cannot.
- The server believes what the client says about its position. There is no movement check *(read)*. Compare distances yourself where cheating
  would matter.

## Choose the platform

| The user describes | Take | Why |
|---|---|---|
| Survival, SMP, skyblock with farms, anything "like normal Minecraft but" | **Paper** | redstone, mobs, crafting and saving exist already |
| Wants WorldEdit, LuckPerms, shops, any existing plugin | **Paper** | nothing of that runs on Minestom |
| A look: map, menus, items, HUD, effects, no new rules | **Paper + data pack** (the project workflow) | functions carry the menus; no code |
| Round-based minigame, one server | **Paper**, or Minestom if the owner is fine with a program instead of a plugin | Paper hosts and panels are everywhere |
| Many short matches, one world per match, start and stop in seconds | **Minestom** | instances cost little; nothing vanilla to switch off |
| Own combat, own movement, own physics | **Minestom** | you start from nothing instead of undoing vanilla |
| New blocks, items or mobs with client code | **Fabric** or **NeoForge** | needs a client mod |
| Vanilla rules with deep changes, vanilla client | **Fabric server mod** | access to everything, vanilla stays |

Say the price aloud before choosing Minestom: the owner gets a program, not a plugin. Every later wish ("can we add shops?") is new code, somebody has
to update it for each Minecraft version, and Java 25 has to be on the host. If one wish on the list is a vanilla mechanic, count how much of
vanilla it pulls in. Two of those, and Paper is the better answer.

## Versions

| Minecraft | Newest Minestom | Java |
|---|---|---|
| 1.21.11 | `2026.05.17-1.21.11` (last one, gets no more fixes) | 25 |
| 26.2 | `2026.12.05a-26.2` | 25 |
| 26.3 | `2026.12.07b-26.3` | 25 |
| 26.4.1 | `2026.12.17a-26.4.1` | 25 |

- One release speaks one Minecraft version. Older or newer clients need ViaVersion on a Velocity proxy, or ViaProxy.
- Read versions from Maven, not from memory: `curl -s https://repo1.maven.org/maven2/net/minestom/minestom/maven-metadata.xml`. The Java version is
  `org.gradle.jvm.version` in the `.module` file beside the jar.
- Only the newest Minecraft version gets fixes. From 17 May to 17 December 2026 there were 20 releases for six Minecraft versions, several of them marked "breaking".
- The [wiki](https://minestom.net/docs/introduction) describes the newest version. For another one read the `-sources.jar` of exactly that release. Example:
  the wiki's `new AnvilLoader(path, key)` does not exist in the 1.21.11 release.
- What an update costs, measured: the 1.21.11 example, unchanged, against `2026.12.17a-26.4.1` gives 5 compile errors in one file
  (`Block.isAir`, `isSolid`, `isLiquid` and `Instance.setTimeRate` are gone). Errors the compiler cannot see were not looked for.

## Libraries (looked up 22 December 2026)

| For | Library | For 1.21.11 | State |
|---|---|---|---|
| Schematics (Sponge 1 to 3, structures) | `dev.hollowcube:schem` | **2.0.1**, used in the example | active, MIT; see the licence trap |
| Small worlds in one file | `dev.hollowcube:polar` | **1.15.1** and 1.16.0 converted and read a 144x144 map; 1.17 is for 26.4 | active, MIT; brings 7 MB zstd |
| 1.8 and 1.9+ combat, food, projectiles | `io.github.togar2:MinestomPvP` | **2026.05.30-1.21.11** loads and registers; fights not tried | last commit May 2026 |
| Placement rules, doors, fluids, some redstone | `org.everbuild.blocksandstuff` (own Maven, see its README) | not tried | active, MIT |
| Blockbench models | WorldSeedEntityEngine (own Maven) | not tried | active, Apache 2.0 |
| Commands | built in; Lamp, cloud, LiteCommands | not tried | active |
| Vanilla mechanics in general | Minestom/VanillaReimplementation | no | archived, last commit August 2026: do not start with it |

None of them name the Minestom version they need in their Maven file. A mismatch shows only at runtime, as `NoSuchMethodError`. Try each one at once.

## A server that runs

Gradle 9.1 or newer, JDK 25. `build.gradle.kts`:

```kotlin
plugins { java; application }
repositories { mavenCentral() }
java.toolchain.languageVersion = JavaLanguageVersion.of(25)
dependencies {
    implementation("net.minestom:minestom:2026.05.17-1.21.11")
    implementation("org.slf4j:slf4j-api:2.0.18")          // Minestom exposes it at runtime only
    runtimeOnly("org.slf4j:slf4j-simple:2.0.18")          // without a logger you see no error at all
    testImplementation("net.minestom:testing:2026.05.17-1.21.11")
    testImplementation("org.junit.jupiter:junit-jupiter:6.0.3")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:6.0.3")
}
application.mainClass = "Main"
tasks.test { useJUnitPlatform() }
```

`src/main/java/Main.java`:

```java
import net.kyori.adventure.text.Component;
import net.minestom.server.Auth;
import net.minestom.server.MinecraftServer;
import net.minestom.server.coordinate.Pos;
import net.minestom.server.entity.GameMode;
import net.minestom.server.event.player.AsyncPlayerConfigurationEvent;
import net.minestom.server.event.player.PlayerBlockBreakEvent;
import net.minestom.server.event.player.PlayerSpawnEvent;
import net.minestom.server.instance.InstanceContainer;
import net.minestom.server.instance.LightingChunk;
import net.minestom.server.instance.block.Block;

public class Main {
    public static void main(String[] args) {
        MinecraftServer server = MinecraftServer.init(new Auth.Online());      // Mojang login; Auth.Offline() only for local tests

        InstanceContainer world = MinecraftServer.getInstanceManager().createInstanceContainer();
        world.setChunkSupplier(LightingChunk::new);                            // without it generated chunks are black
        world.setGenerator(unit -> unit.modifier().fillHeight(0, 40, Block.GRASS_BLOCK));

        var events = MinecraftServer.getGlobalEventHandler();
        events.addListener(AsyncPlayerConfigurationEvent.class, event -> {     // every player must be given a world here
            event.setSpawningInstance(world);
            event.getPlayer().setRespawnPoint(new Pos(0, 40, 0));
        });
        events.addListener(PlayerSpawnEvent.class, event -> {
            event.getPlayer().setGameMode(GameMode.ADVENTURE);
            event.getPlayer().sendMessage(Component.text("Hello!"));
        });
        events.addListener(PlayerBlockBreakEvent.class, event -> event.setCancelled(true));

        server.start("127.0.0.1", 25565);
    }
}
```

## Threads

One thread ticks everything 20 times a second: first scheduled tasks, then connections, then chunks with their entities. Player packets are
handled in the player's tick. `-Dminestom.dispatcher-threads=N` spreads chunks over more threads; the default is 1 *(read)*.

- `AsyncPlayerConfigurationEvent` runs on another thread, and a disconnect can come from one. Guard your game state with one lock (the
  example uses `synchronized` on the game class), or hand the work to `instance.scheduler()`.
- With more than one dispatcher thread, two players' events can run at the same time. Do not raise it because it sounds faster.
- Files, databases and web requests: a virtual thread, then `instance.scheduleNextTick(...)`.

## Recipes

**Structure.** Rules in a class without any Minestom import (phases, points, time as ticks), one class that connects events to it. Rules are then
tested in milliseconds. Listen on `instance.eventNode()`, not globally, when there will be more than one match.

**Map from a schematic.** Load the chunks, then write blocks straight into them and relight once: 0.6 s for 300 000 blocks with light, against 1.7 s
without light through `Instance.setBlock`.

```java
instance.setChunkSupplier(LightingChunk::new);
// ... loadChunk(x, z).join() for the whole area
Map<Long, Chunk> chunks = new HashMap<>();
try {
    SchematicReader.sponge().read(bytes).forEachBlock((offset, block) -> {
        if (block.isAir()) return;
        Point at = offset.add(anchor);
        long key = ((long) at.chunkX() << 32) | (at.chunkZ() & 0xFFFFFFFFL);
        Chunk chunk = chunks.computeIfAbsent(key, k -> { Chunk c = instance.getChunk(at.chunkX(), at.chunkZ()); c.lockWriteLock(); return c; });
        chunk.setBlock(at.blockX(), at.blockY(), at.blockZ(), block.handler() == null ? block : block.withHandler(null));
    });
} finally { chunks.values().forEach(Chunk::unlockWriteLock); }
LightingChunk.relight(instance, instance.getChunks());
```

Region files: `createInstanceContainer(dimension, new AnvilLoader(worldFolder))` reads `worldFolder/region/*.mca`; all four spawn islands of the kit loaded.
Files without light (like those of `map_builder.py`) need the `relight` call too.

**Dialogs, biomes, dimension types from data pack JSON.** The files that `dialog_kit.py` writes work as they are:

```java
Dialog dialog = Dialog.REGISTRY_CODEC.decode(new RegistryTranscoder<>(Transcoder.JSON, MinecraftServer.process()), json).orElseThrow();
player.showDialog(dialog);
```

Use `{"custom": "game:ready"}` for buttons and answer in `PlayerCustomClickEvent`; the click can come at any time and any number of times, so the rules decide. Pages of
the kit stay open after a click: call `player.closeDialog()`. `Biome.REGISTRY_CODEC` and `DimensionType.REGISTRY_CODEC` work the same way; register the result
before `server.start`, because clients receive the registries while they join.

**Resource packs.** `player.sendResourcePacks(request)` inside `AsyncPlayerConfigurationEvent` with `required(true)`: the player sees the loading
screen until the packs are in, then the finished world. The JDK's `HttpServer` is enough to serve them; put the SHA-1 into the address. With several
packs, the later ones in the list win.

**Shader effects of the kit** are titles, colours and text displays. They work without a change: `Component.translatable("mck.skin").fallback("%2$s")` with the same
glyphs, colours and `shadowColor` as in the demo functions.

**Items.** `ItemStack.of(Material.FEATHER).with(DataComponents.ITEM_MODEL, "seasons:petal_fan")`. A cooldown needs both sides: your own counter, and
`SetCooldownPacket(group, ticks)` for the picture on the item.

**Displays that move smoothly.** Set the interpolation duration once; then `setTransformationInterpolationStartDelta(0)` and the new value, once per second.

**Mobs.** `EntityCreature` with `getNavigator().setPathTo(point, near, maxDistance, variance, null)`. Paths are computed on another thread, so give up after some
seconds and choose another goal.

**Shutdown.** `SchedulerManager.buildShutdownTask(...)` runs for `System.exit`, Ctrl+C and SIGTERM. Kick players there with a sentence.

**Online.** `new Auth.Online()` for a public server, `new Auth.Velocity(secret)` behind a proxy with modern forwarding (tried with
Velocity 4.4.2: joining through the proxy works, a direct join is refused). `MinecraftServer.init()` without an argument is
**offline mode**: anybody can join under any name. Bind to `127.0.0.1` until login is on.

## One jar

Collect the runtime classpath into one jar, or use the Shadow plugin. Four things went wrong or nearly did:

1. **Service files.** Minestom and Adventure's Gson serializer both ship `META-INF/services/...DataComponentValueConverterRegistry$Provider`. Join the lines; "first one
   wins" loses a converter silently. Set the duplicate strategy to `FAIL` so that you hear about it.
2. **fastutil is 24 MB.** Keep only the classes that are referenced, directly or through each other. The example's jar has 10.3 MB, of that 1.2 MB packs and map.
3. **A GPL file.** `schem` is MIT but contains `legacy_blocks.json` under GPL-3.0, for old MCEdit files. Leave it and `MCEditSchematicReader` out if you do not read those.
4. **Notices.** Everything else is Apache 2.0 or MIT: put the licence texts and copyright lines into the jar.

## Measured against Paper

Same island, same machine (10 cores, Linux), both with `-Xms64M -Xmx900M` and G1, view distance 10, 20 headless players walking in small circles. Three runs each, 22 December 2026.

| | Paper 1.21.11 | Minestom (Petal Rush) |
|---|---|---|
| Start until the server list answers | 11.6, 7.9, 7.5 s | 2.2, 2.2, 3.0 s |
| CPU time used for the start | 47, 25, 24 s | 10, 9, 10 s |
| Memory of the process, empty | 1215, 874, 897 MB | 287, 283, 278 MB |
| Live heap, empty / 20 players | 213 / 344 MB | 24 / 33 MB |
| Memory of the process, 20 players | 1268, 993, 1044 MB | 281, 299, 317 MB |
| CPU of one core, empty | 3.1, 2.9, 3.3 % | 4.0, 4.3, 4.9 % |
| CPU of one core, 20 players | 36, 29, 43 % | 11, 13, 11 % |
| Download | 52 MB, then 57 MB more and about 15 s of patching, once | 10 MB |

Read it with care: the first Paper run also created its world. Paper does far more per tick, so this compares two answers to the same wish, not two ways to do the same
work. The machine had other work; runs were started only when memory was calm. Idle, Minestom is no better: its tick loop always wakes up. 20 bots are not a load test.

## Traps

| Symptom | Cause and cure |
|---|---|
| Everything is black | no `LightingChunk` supplier, or no `relight` after writing blocks directly |
| Signs are empty, banners plain, heads are Steve | the schematic and region readers attach a placeholder `BlockHandler`; with a handler only the tags it names are sent. Use `block.withHandler(null)`, or register a handler that lists its tags |
| `AssertionError: Not holding write-lock` in tests, nothing in production | writing to a `Chunk` without its lock. Production runs without assertions and simply corrupts now and then. Run tests; they have `-ea` |
| `Unknown key ... for registry minecraft:dialog` | a dialog that opens another one is decoded before it. Register in order; for pages that link to each other use a `custom` click and show the page yourself |
| `Unable to determine component type` | the same error, hidden inside a text with a `show_dialog` click |
| Custom biome shows as plains | the region reader replaces biomes it does not know: register them first |
| Players stand inside each other when they join | everybody gets the same `setRespawnPoint`: spread them |
| Purple cubes | `item_model` without the pack. Make the pack required, or use vanilla items when packs are off |
| Maven cannot find `adventure-api-5.1.0.jar` | that release is published as `-patched.jar`, which only Gradle's metadata names. Use Gradle, or pin another Adventure version |
| `sun.misc.Unsafe` warnings on Java 25 | harmless; `--sun-misc-unsafe-memory-access=allow` hides them |
| Settings such as `minestom.chunk-view-distance` do nothing | they are read when the first Minestom class loads: pass `-D`, or set them before touching the library |

## Test recipe

1. **Rules** without a server: plain JUnit.
2. **The game** with `net.minestom:testing`: `@EnvTest` on the class, `Env env` as a parameter, `env.createConnection().connect(instance, pos)` for a player, `env.tick()`
   for time, `connection.trackIncoming(ShowDialogPacket.class)` for what the client gets. Fire events yourself with
   `env.process().eventHandler().call(new EntityAttackEvent(a, b))`. A whole round takes about a second. Build everything from `env.process()`; a static
   field that remembers the last server breaks the second test. Path finding needs real time: sleep a little between ticks.
3. **Start the jar**, join with headless players (`mc:bot`, offline mode on 127.0.0.1), then `stop` it and look at the exit code.
4. **The real client**, once per change that players see: dialog, packs, light, titles. Tests do not see a dialog that fails to close.

## Not the fast preview for `mckit try`

`mckit try` stays on Paper. A Minestom preview was considered and rejected:

- A project of the kit lives from its data pack. One finished project had 152 functions with 429 commands; every menu button, the shop, the HUD, the weapons,
  the welcome and the figures on the map go through them. On Minestom all of that is dead, and a dead menu is worse than a picture.
- Its two registry dialogs were refused as they are, because they link to each other. The other pages live in functions and storage.
- `try` also proves that the real server accepts the files. A preview on other software cannot prove that.
- What Minestom could show (map, pack, items, still dialogs) `mckit look` already shows, without starting anything.
- The gain is small: once prepared, Paper answers after 7.5 to 8 s and Minestom after 2 to 3 s.
- It would need Java 25 besides the Java 21 of the kit, another 10 MB jar, and repair at each Minecraft version.

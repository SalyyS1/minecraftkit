# Client And Projection

Use this with `mc:client`. First question for every request: must it work on an unmodified client, or may players install a mod?
The complete server-side example is `showcase/client` in the source repository (SeasonLens): each player sees their own season on the same island.

## Decision table

| You want | Unmodified client | How | Cost |
|---|---|---|---|
| Other blocks for one player | yes | `Player.sendMultiBlockChange(Map<Position, BlockData>)` | you must resend after chunk load |
| Text, item or block floating in the air for one player | yes | display entity, hidden by default, `showEntity` | a real entity you must remove |
| Particles, weather, time, border, boss bar, sidebar for one player | yes | `spawnParticle`, `setPlayerWeather`, `setPlayerTime`, Adventure | almost none |
| Other colours of grass, leaves and water for one player | yes | biome packet, needs [NMS](nms-and-mappings.md) | one server version per module |
| New models, textures, sounds | yes, with a resource pack | item model in a display entity, see `mc:pack` and `mc:model` | player can refuse the pack |
| Outline for one player | yes | metadata packet, see [packets](packets-and-protocols.md) | one server version per module |
| Entity without any server entity | yes | PacketEvents, ProtocolLib; on Fabric servers [Polymer](https://github.com/Patbox/polymer) | ids, order, range and clicks are your job |
| New keys, own screens, real new blocks, shaders in code | no | Fabric or NeoForge mod, see `references/mod-development.md` | everybody must install it |
| Bedrock players | separate client | [Geyser](https://github.com/GeyserMC/Geyser) translates part of the above | test it, or offer a simpler view |

## The rule behind all of it

The server decides, the client only draws. Never read a fact back from a projection: which item is sold, who was hit and
where a player may stand come from the real world.

For fake blocks this has a hard consequence: **keep the collision the same.** The server checks movement against the real
world. A fake wall can be walked through, a fake floor makes the player fall and jump back, a fake hole traps them.

| Real block | Safe fake block |
|---|---|
| full cube (grass block, leaves) | another full cube: snow block, podzol, wool, other leaves |
| no collision (air, flower, short grass) | no collision: `snow[layers=1]`, leaf litter, petals, air |
| water | water only. Fake ice lets the client walk where the server sees swimming |
| slab, stairs, path, farmland, fence | leave it |

`snow[layers=1]` has no collision; two layers already have. SeasonLens has a unit test that runs every season over
thousands of positions and compares the result with these two lists.

## Fake blocks in practice

```java
Map<BlockPosition, BlockData> changes = new HashMap<>();
changes.put(Position.block(x, y, z), Bukkit.createBlockData("minecraft:snow[layers=1]"));
player.sendMultiBlockChange(changes);       // grouped into one packet per 16 x 16 x 16 section
```

The client forgets or loses your blocks in these cases:

| What happens | What you do |
|---|---|
| Chunk is sent (join, walking, teleport, respawn) | `PlayerChunkLoadEvent` (Paper): scan and send again for this chunk |
| Chunk leaves the client | `PlayerChunkUnloadEvent`: forget your record, send nothing |
| Player clicks a fake block | the server answers with the real one: send yours again one tick later |
| Real block changes | the server sends the real one. Accept it, unless you want to paint the new block too |
| World change, quit | forget everything, remove your entities |
| Player turns it off, plugin stops | send the real blocks: `block.getBlockData()` at that moment, not a copy from earlier |

Keep a record of what each client shows, by chunk. It is the only way to undo exactly what you did.

## Pipeline that stays fast

```text
main thread   take ChunkSnapshot (a few per tick)
async         read the snapshot, decide what changes (pure logic, no Bukkit calls except the snapshot)
main thread   queue the changes, sorted by distance from the player
every tick    grow the circle, send what it passed, at most N blocks
```

- The queue gives the animation and the limit in one step: a circle that grows by `speed` blocks per tick, and a budget.
  When the budget is too small, the wave gets slower and nothing is lost.
- Do not let the circle run past chunks that are not scanned yet, or it has holes.
- Give every start a number. An async result with an old number is thrown away, for example after a quick second command.
- Cover a radius around the player, not the whole view distance, and undo chunks that fall behind (with one chunk of slack).
  The record costs memory per player.
- `BlockData` parsing is slow: parse each text once and keep it.

## Holograms for one player

```java
TextDisplay title = world.spawn(spot, TextDisplay.class, display -> {
    display.setVisibleByDefault(false);     // before it is tracked, so nobody else ever receives it
    display.setPersistent(false);           // never saved, so a crash leaves nothing behind
    display.setBillboard(Display.Billboard.CENTER);
    display.text(Component.text("Winter"));
});
player.showEntity(plugin, title);
```

- Say it honestly: this is a real server entity that only one client receives. Commands such as `/kill @e` can find it.
- Smooth motion: set a transformation, `setInterpolationDelay(0)` and `setInterpolationDuration(20)`. One update per second
  is enough for a turning icon; the client fills in the frames.
- Turn at most a quarter per step. A half turn is ambiguous, and a full turn is no movement at all.
- Remove it on quit, world change, distance and plugin stop.

## Camera

For whole scenes use `scripts/cutscene_kit.py`, see [cutscenes](cutscenes.md). In a plugin of your own: spectate an ItemDisplay and teleport it every tick with teleport duration 3.

`setSpectatorTarget`, or a mount on an invisible display entity, are enough for a short scene. Treat it as a session with one
exit path that always runs: end, sneak, damage, death, teleport, quit, plugin stop, and a time limit. Restore game mode, location
and flight as they were. Never leave a player without a way out.

## Client mods

Pin Minecraft, loader, API and Java. Keep network payloads small and checked on both sides. Client code belongs in a client
entrypoint, otherwise a dedicated server crashes on a missing class. If the server lacks your plugin, the mod must stay quiet.
Not built here: hidden clients, anti-cheat bypasses, session or token access, code loading.

## Pitfalls

- **A command that refuses `/execute as`.** `requires(source -> source.getExecutor() instanceof Player)` fails for
  `/execute as Mira run lens winter`, because requirements are tested while parsing, before `as` applies. Check permission
  in `requires` and the executor in `executes`.
- **Leaves that ignore the season.** Oak, jungle, acacia, dark oak, mangrove leaves and grass take the colour of the *biome*.
  Cherry, azalea and pale oak leaves have a fixed colour. Vanilla has no orange leaves: SeasonLens uses wool and
  terracotta, mixed per block. A smooth noise alone gave large flat red surfaces.
- **A title that hides the view.** A text display at scale 1, five blocks away, covered the middle of the screen. Use a
  smaller scale, and let owners switch it off.
- **Particles outlive the switch.** Falling leaves stay for several seconds after the season changed. Wait before a screenshot.
- **Bukkit in unit tests.** `Tag` and `Material.isOccluding()` need a running server. Turn blocks into a small enum of roles at
  the edge, and test the rules with roles.
- **Undo from a snapshot.** If you restore the block data from the time of the scan, a player who built in between sees old
  blocks. Read the real block at the moment of the undo.

## Test recipe

1. Unit tests without a server: collision lists, order and budget of the wave, exact undo with negative coordinates.
2. Real client, one player: on, switch season in the middle of a wipe, walk 10 chunks away and back, teleport, click a fake
   block, change world, off. After "off" the view must be equal to a screenshot from before.
3. Prove that the world did not change: `/execute if block <x y z> <real block>` while the client shows something else.
4. Two players with different settings at the same time.
5. Read both logs: no error from your plugin, no warning about chunks or entities.

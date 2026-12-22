# Packets And Protocols

Use this with `mc:protocol`. A packet statement is only true for one Minecraft version, one phase and one direction.
The complete example is `showcase/protocol` in the source repository (PacketScope): a read-only packet meter and per-viewer outlines.

## Choose the highest layer that can do it

| Need | Use | Why not lower |
|---|---|---|
| Fake blocks, equipment, potion effect, hurt tilt, weather, time for one player | Paper API (`sendMultiBlockChange`, `sendEquipmentChange`, ...) | no packet code to update |
| Hologram for one player | display entity + `Player.showEntity` | the server handles tracking |
| Send or change packets in a plugin that must run on many versions | [PacketEvents](https://github.com/retrooper/packetevents) or [ProtocolLib](https://github.com/dmulloy2/ProtocolLib) | they carry the version differences |
| One exact Paper version, a packet the API cannot send | paperweight and vanilla packet classes, see [NMS](nms-and-mappings.md) | typed classes, checked by the compiler |
| Look at raw frames, count bytes | your own Netty handler | nothing else sees the encoded size |
| Own data between your mod and your plugin | plugin messages (`Player.sendPluginMessage`) or payload types on Fabric | vanilla ignores unknown channels |
| Other client versions on one server | [ViaVersion](https://github.com/ViaVersion/ViaVersion) (newer clients), [ViaBackwards](https://github.com/ViaVersion/ViaBackwards) (older clients), [ViaRewind](https://github.com/ViaVersion/ViaRewind) (1.7 and 1.8) | each covers one direction; none is lossless |
| A client or server without Minecraft | [MCProtocolLib](https://github.com/GeyserMC/MCProtocolLib), [minecraft-data](https://github.com/PrismarineJS/minecraft-data) | pin one game version |

## Four words to get right

- **Direction.** *Clientbound* goes to the client, *serverbound* comes from it. The same id means different packets in each.
- **Phase.** handshake, then status or login, then configuration, then play. Ids start at 0 again in every phase.
  A player can go back from play to configuration while online.
- **Id.** Renumbered in almost every version. Never write ids into code: ask the running server.

  ```java
  GameProtocols.CLIENTBOUND_TEMPLATE.details().listPackets((type, id) -> names.put(id, type.id().getPath()));
  ConfigurationProtocols.SERVERBOUND_TEMPLATE.details().listPackets(...);
  ```

- **Bundle.** The server can wrap several clientbound play packets in a `ClientboundBundlePacket`. On the wire it does not
  exist as a packet: it is a `bundle_delimiter`, the packets, and another `bundle_delimiter`. The client applies all
  of them in one frame. Use it for spawn plus metadata plus team, so no half-finished entity is visible.

### The phase does not switch in both directions at once

| Direction | Leaves play after | Returns to play after |
|---|---|---|
| clientbound | `start_configuration` | `finish_configuration` |
| serverbound | `configuration_acknowledged` | `finish_configuration` |

Between `start_configuration` and `configuration_acknowledged` the client still sends play packets. So keep one phase
per direction. `PhaseTracker` in the showcase is 30 lines and has tests.

## The pipeline of a Paper 1.21.11 connection

```text
from the client:  decrypt -> splitter -> decompress -> [tap] decoder -> ... -> packet_handler
to the client:    packet_handler -> ... -> unbundler -> encoder -> [tap] compress -> prepender -> encrypt
```

The order in the pipeline is one list; inbound data runs from head to tail, outbound from tail to head.
Names are constants in `net.minecraft.network.HandlerNames`. `decrypt` and `encrypt` exist on online-mode servers only,
`compress` and `decompress` when the threshold in `server.properties` is not -1.

| Place your handler | You see |
|---|---|
| before `decoder` (inbound), before `encoder` (outbound) | one `ByteBuf` per packet: VarInt id + fields, not compressed |
| before `packet_handler` | packet objects; bundles still in one piece |

## A safe tap

```java
channel.eventLoop().execute(() -> {
    ChannelPipeline pipeline = channel.pipeline();
    if (pipeline.get(IN) == null && pipeline.get(HandlerNames.DECODER) != null) {
        pipeline.addBefore(HandlerNames.DECODER, IN, new Tap(...));
    }
});
```

```java
@Override public void channelRead(ChannelHandlerContext context, Object message) throws Exception {
    if (message instanceof ByteBuf frame) meter.count(Frames.peekId(frame), frame.readableBytes());
    super.channelRead(context, message);      // always the same object, always exactly once
}
```

1. **Two handlers, not one.** The place before `decoder` sees inbound frames; the place before `encoder` sees outbound frames.
   No single position sees both as plain frames.
2. **Read with `getByte(index)`,** never `readByte()`. Moving the reader index breaks the next handler.
3. **Do not keep, retain or release the buffer.** Pass it on. Copy numbers, not data.
4. **Install and remove on the event loop** of that connection, and look for your own name first, so a reload cannot add it twice.
5. **During a phase change** vanilla replaces `decoder` with `inbound_config` for a moment. If the name is missing, do nothing.
6. **One handler object per connection.** It holds the phase, so it must not be `@Sharable`.
7. **Remove it when the plugin stops.** Otherwise the old class loader stays in every open connection.

## Threads

| Code | Thread | May do |
|---|---|---|
| Netty handler, most packet library callbacks | event loop of the connection | count, compare, copy small values |
| Bukkit events, commands on Paper | main thread | worlds, entities, inventories |
| `connection.send(packet)` | any | hands over to the event loop |

Blocking in a handler stops every player on that event loop. To act on a packet, copy the values and schedule a task
(on Folia: the scheduler of the entity), then check everything again there: the player may be gone.
For a meter, `ConcurrentHashMap` with `LongAdder` is enough, and swapping the whole map once per second avoids locks.

## Sending: an outline that one player sees

The API can only make an entity glow for everybody. Per viewer:

```java
EntityDataAccessor<Byte> FLAGS = new EntityDataAccessor<>(0, EntityDataSerializers.BYTE);   // slot 0: shared flags
byte real = entity.getEntityData().get(FLAGS);
DataValue<Byte> glow = SynchedEntityData.DataValue.create(FLAGS, (byte) (real | 1 << 6));
connection.send(new ClientboundSetEntityDataPacket(entity.getId(), List.of(glow)));
```

- Start from the real flags. Sending only `1 << 6` would end sneaking, fire and invisibility on that client.
- The client keeps the bit until the server sends the flags again, for example when the entity catches fire. Repeat about
  twice per second, or change the outgoing packet.
- The colour is the colour of the entity's team. A `PlayerTeam` built on a `new Scoreboard()` and sent with
  `ClientboundSetPlayerTeamPacket` exists only on that client. Leave entities alone that are in a real team.
- Undo everything: real flags, then `createRemovePacket(team)`.

## Fake entities

If you must send an entity that does not exist on the server: take the id from the server's own counter
(`Bukkit.getUnsafe().nextEntityId()`), send spawn, metadata, equipment and passengers in one bundle, repeat it when the
player comes back into range, and send the remove packet on range exit, quit and disable. Clicks on it arrive with that id,
so look it up in your own table and check distance and permission. Prefer a real display entity where it can do the job.

## Untrusted input

Every serverbound field can be forged. Limit sizes before allocating, reject NaN and infinite coordinates, and check
permission on the server after decoding. Do not log chat, custom payloads or login packets: they carry private messages and
session data. PacketScope counts names and sizes and never looks at the content. Client brand and version are hints, not proof.

## Pitfalls

- **The meter measures itself.** With an open sidebar, `set_score` was the busiest clientbound packet: about 19 per second and
  2.5 kB per second. Send only lines that changed, and tell the reader.
- **Sizes are not traffic.** Next to the codec you see sizes before compression.
- **A command that refuses `/execute as`.** Check the executor in `executes`, not in `requires`; requirements are tested before
  `as` applies.
- **A version check that is too kind.** Packet classes link late. A plugin with typed packets should stop at startup on any
  Minecraft version it was not built for.

## Test recipe

1. Unit tests: VarInt peek on good, empty and endless input, with the reader index unchanged; phase tracking in both directions;
   rates over the window.
2. Real client: join, open the meter, walk, summon mobs, and compare with what you expect (one `client_tick_end` per tick,
   `bundle_delimiter` always an even number in total).
3. Open it twice, quit while it is open, stop the server while it is open. No error in either log.
4. If you support translated clients, repeat it with each of them.

---
name: mc-protocol
description: "Inspect, send and debug Minecraft packets: direction, phase, ids, codecs, bundles, Netty pipeline handlers, ProtocolLib, PacketEvents, ViaVersion family, MCProtocolLib and custom payloads. Use whenever packet, protocol, codec, Netty, ProtocolLib, PacketEvents, ViaVersion, custom payload, or wire format is mentioned."
---

# Minecraft Packets And Protocols

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.

A packet statement needs a Minecraft version, a phase and a direction. Without them it is a guess.

## Workflow

1. Record server and client versions, phase, direction, proxies or translators, and the packet library with its version.
2. Read `references/packets-and-protocols.md`. Start with its first table: often the Paper API can do it without packets.
3. Never write packet ids into code. Use typed packets, or read the ids from the running server.
4. Name the thread of every step. A network callback may count and copy; world access is scheduled to its owner.
5. Add and remove pipeline handlers on the event loop of the connection, exactly once, and take them out when the plugin stops.
6. Test with the real client: join, use, quit while active, stop the server while active. Test each translated client you claim.

Working example in the source repository: `showcase/protocol` (PacketScope).

## Limits

For interoperability, debugging and visuals. No reading of other players' chat or login data, no credential or session theft, no crash or exploit packets, no anti-cheat bypass. Log names and sizes, not contents.

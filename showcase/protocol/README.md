# PacketScope

Shows what your own connection is doing: packet names, packets per second and bytes per second, live in a sidebar.
It also draws outlines around nearby creatures that only you can see.

For Paper 1.21.11 exactly, Java 21. On any other version the plugin refuses to start and says why. No other plugin is needed.

## Install

1. Copy `PacketScope-1.0.0.jar` into the `plugins` folder and start the server.
2. As an operator, type `/packets top`.

| Command | What it does |
|---|---|
| `/packets top` | the ten busiest packets, both directions |
| `/packets top in`, `/packets top out` | one direction only |
| `/packets top all entity` | only packets with "entity" in the name |
| `/packets stop` | closes the list and takes the handlers out of the connection |
| `/packets glow` | outlines on or off: blue for peaceful creatures, gold for enemies |

Permission: `packetscope.use`, operators only by default. ▲ is from you to the server, ▼ is from the server to you.

## How it works

```text
from the client:  splitter, decompress, [packetscope_in], decoder, ..., packet_handler
to the client:    packet_handler, ..., encoder, [packetscope_out], compress, prepender
```

1. Two small Netty handlers sit next to the vanilla codec. There, a packet is one frame: a number and its fields.
2. `Tap` reads the number and the length without moving the reader, then passes the same frame on. It never looks at the content.
3. The number means something else in every phase and direction. `PhaseTracker` follows the phase, `PacketNames` asks the running server for the names.
4. Counting happens on the network thread, drawing once per second on the main thread.
5. For the outlines the server sends a copy of the real entity flags with one bit added, and a team for the colour that exists on your client only.

The list is made of packets too: expect up to 20 `set_score` per second while it is open.
Sizes are before compression, so the real traffic is smaller. `bundle_delimiter` marks the start and the end of a group of packets
that the client applies in the same frame.

## Privacy

You can only watch your own connection. Names and sizes are counted; chat, positions and other contents are never read or stored.

## Build

```
./gradlew build
```

The first build downloads the Paper development bundle and takes some minutes. The plugin is written to `artifacts/`.

## Tested

- Paper 1.21.11 build 133 and the vanilla 1.21.11 client.
- client_tick_end showed exactly 20 per second, as expected from a client that runs at full speed.
- The server reported 139 play packets to the client and 66 from it.
- Leaving the game with the list and the outlines open caused no error.
- On Paper 26.3 the plugin refuses to start and names the reason.

## Limits

- Works on Minecraft 1.21.11 only.
- Sizes are before compression, so the real traffic is smaller.
- The list itself needs packets and shows up in its own numbers as set_score.
- Tested with peaceful creatures; the gold colour for enemies was not looked at.
- Not tested together with ViaVersion, ProtocolLib or PacketEvents, or in online mode.

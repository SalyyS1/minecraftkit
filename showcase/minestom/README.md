# Petal Rush

A small, complete Minecraft server that is one game: the wind has scattered Mira's blossoms over the spring island, and everybody has 90
seconds to gather the most. Golden blossoms count five, a wind fan lets you dash, and a cheeky fox eats what you leave behind. Hit the fox or
a rival and they drop some. One to eight players; alone you play for a medal.

It is written with [Minestom](https://github.com/Minestom/Minestom), a library for servers without vanilla Minecraft inside. There is no
Paper and no plugin here: the jar is the whole server. Players join with the normal, unmodified Minecraft **1.21.11**.

## Play

1. Install **Java 25** (Minecraft 1.21.11 itself needs only 21, Minestom needs 25).
2. Put `PetalRush-1.0.0.jar` into an empty folder and run `java -jar PetalRush-1.0.0.jar`. It is ready after a few seconds.
3. In Minecraft 1.21.11: Multiplayer, Direct Connection, `localhost`. Accept the resource packs, then press **I'm ready**.

Type `stop` in the console, or press Ctrl+C, to close it. Nothing is saved, so there is nothing to lose.

| In the game | |
|---|---|
| Walk over a blossom | gather it |
| Right-click with the fan | dash, every four seconds |
| Hit the fox or a player | they drop up to five or three blossoms; a player is then safe for three seconds |
| Click Mira, or `/menu` | the page with the rules |
| `/ready` | the same as the button |

Texts are English, or Vietnamese when the player's game is in Vietnamese.

## With friends

The first start writes `petal-rush.properties`, with an explanation for each line. For players on other computers set:

```
address=0.0.0.0
pack-address=the address your friends type
```

and open the ports 25565 (game) and 25566 (resource packs). Leave `login=mojang`: it checks that players are who they say. Behind a Velocity
proxy use `login=velocity` with the proxy's forwarding secret, and let only the proxy reach the port. `login=offline` is for tests on your
own computer.

## How it is built

| File | What it does |
|---|---|
| `Round` | all rules: phases, time, points, medals. No Minestom class, so its tests run in milliseconds |
| `Walk` | finds the places a player can walk to, so that no blossom lands on a roof |
| `Game` | connects the rules with players, blossoms, the fox and the events |
| `Island` | reads the schematic into chunks, sets the biome, lights it once |
| `Vanilla` | reads data pack files: the dialog, the biome and the dimension type are ordinary JSON |
| `Packs` | sends three resource packs from a small web server inside the program |
| `Effects` | titles, rings and gleaming text of the Server Effects pack |
| `Blossom`, `Fox`, `View`, `Texts`, `Config`, `Main` | what the names say |

The map, the Four Seasons pack and the Server Effects pack are the downloads of the other showcases, without a change. They work because they
live in the player's game, not in the server.

## Build

You need JDK 25.

```
./gradlew build
```

runs the tests and writes `artifacts/PetalRush-1.0.0.jar`. The source download has everything. In the MCKit repository run
`python3 assets.py` first; it collects the map, packs and dialogs into `assets/`.

The jar holds the libraries too. Of fastutil only the classes in use are packed, which saves about 20 MB. Licences are in
`META-INF/licenses`, and in `licenses/` here.

## Another map, another version

- **Map:** replace `assets/map.schem` with a Sponge schematic, and set `Island.ARRIVAL` to the block where players stand. The game looks for
  walkable places itself.
- **Version:** a Minestom release speaks exactly one Minecraft version. Change `minestom` in `build.gradle.kts` to a release whose name ends
  in your version. Expect to repair some code.

## Tested

- Real 1.21.11 client: packs, dialog, ready button, countdown, blossoms, dash, golden blossom, winner and reset. Pictures and clip come from that game, with other players played by bots.
- 26 automated tests; the ones for the game play whole rounds on a real Minestom process without a network.
- 20 headless players at once, three runs. Ready 2 to 3 seconds after the start, about 300 MB of memory. Paper with the same island: 7.5 to 12 seconds and 0.9 to 1.3 GB.
- Behind a Velocity 4.4.2 proxy: joining through it works, joining past it is refused.

The measurements and how they were made are in `references/minestom.md` of MCKit.

## Limits

- No plugins and no data pack functions run on Minestom. For survival or existing plugins take Paper.
- Minestom trusts the position the client reports, and the game has no protection against cheating.
- Nothing is saved: no statistics, no ranking after a restart.
- Login with real accounts and play over a real network were not tried.

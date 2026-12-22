# Cutscenes

Two short films inside Minecraft Java 1.21.11: a tour for new players and the entrance of a boss. Data pack and resource pack only, no mod, no plugin. Works on Paper.

| File | What it is |
|---|---|
| `tour-datapack.zip`, `tour-resourcepack.zip` | 25 seconds over the spring island of the Four Seasons spawns. Mira the gardener walks up and talks. Starts by itself for new players |
| `boss-datapack.zip`, `boss-resourcepack.zip` | 14 seconds: Crescent Horn rises, walks to the players and roars. Plays wherever you start it |
| `tour.json`, `boss.json`, `mira.png`, `boss_beast.bbmodel` | what the packs were made from: change them and build again |

## Install

1. Put the data pack into `world/datapacks` and run `/reload`.
2. Give the resource pack to the players: `resource-pack=` in `server.properties`. If you have a server pack already, merge the folders; nothing in it replaces a file of the game. Without it the tour plays without fades and bars, and the boss is a missing-model cube.
3. The tour needs the spring island from [four-seasons-spawns.zip](https://salyys1.github.io/minecraftkit/map.html) with its dimension `seasons:spring`. For your own spawn write your own places into `tour.json`.

## Use

| Command | Who | What |
|---|---|---|
| `/trigger welcome` | everybody | watch the tour again |
| `/function tour:play/welcome` | operator | the tour for yourself |
| `/execute positioned X Y Z rotated 0 0 run function boss:near/crescent_horn` | operator, command block | the entrance for everybody within 40 blocks. The boss walks from 10 blocks behind this place towards the south. Needs 20 free blocks ahead and 12 behind |
| `/function boss:check/crescent_horn` | operator | says when the camera would be inside a block here |
| `/function tour:stop_all`, `boss:stop_all` | operator | everybody out at once |
| `/function tour:uninstall`, `boss:uninstall` | operator | before you delete the pack |

Sneaking skips. Afterwards everybody stands where he stood, with his game mode and flight.

To let the fight begin, add a line to the scene in `boss.json`. It runs once when the film is over, also when everybody skips:

```json
"finish": ["summon minecraft:ravager ^ ^ ^-2"]
```

## Make your own

You need Python 3.10 or newer with numpy and Pillow, and a clone of the kit:

```
python scripts/cutscene_kit.py moves scene.json --target 43 76 -33 --size 34 --moves reveal,orbit,approach
python scripts/cutscene_kit.py preview look.jpg scene.json
python scripts/cutscene_kit.py pack out scene.json
```

Or tell your assistant: "Make a flight around our castle at 120 80 -40 with the name of the server at the end." All fields of the JSON file are in `references/cutscenes.md`.

## Tested

Paper 1.21.11 build 133 with the vanilla 1.21.11 client and two bots. Both scenes were played from start to end and filmed; the film on the website is that recording. New players were sent into the tour, the second one waited until the first was out. Two players watched the boss together; one skipped, the other saw the end. Place, game mode and creative flight were given back, also to a player who left the server in the middle and came back. A cut over 135 blocks waited in the dark, and nothing was left in the world. All commands passed the parser of 1.21.11.

Not tried in the game: a restart or `/reload` in the middle of a scene, two different scenes at the same time, the Mojang server without Paper, a slow connection. Nobody has listened to the sounds yet.

## Limits

- Mira and the boss are real entities: everybody nearby sees them. A scene with actors therefore plays once at a time on one spot, and the next viewer waits.
- Without the resource pack there are no fades and bars, and one empty boss bar stands at the top.
- Flight that a plugin gives in survival has to be given again. Whoever was riding gets off.

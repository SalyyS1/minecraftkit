# Cutscenes

Two short films inside Minecraft Java 1.21.11: a tour for new players and the entrance of a boss. Data pack and resource pack only, no mod, no plugin. Works on Paper.

| File | What it is |
|---|---|
| `tour-datapack.zip`, `tour-resourcepack.zip` | 23 seconds over the spring island of the Four Seasons spawns. Mira the gardener walks up and talks. Starts by itself for new players |
| `boss-datapack.zip`, `boss-resourcepack.zip` | 15 seconds: Crescent Horn rises, walks to the players, roars and stares into the camera. Afterwards he stands there. Plays wherever you start it |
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
| `/function tour:stop_all`, `boss:stop_all` | operator | everybody out at once; the boss who was left standing goes too |
| `/function tour:uninstall`, `boss:uninstall` | operator | before you delete the pack |

Sneaking skips. Afterwards everybody stands where he stood, with his game mode and flight. If several new players join during a tour, they wait for its end and then see the next one together.

After the scene the boss only stands there (`"stay": true` in `boss.json`), until the next showing, `boss:stop_all`, `/reload` or a restart. To let a fight begin, take that line out and summon your own mob. The command runs once when the film is over, also when everybody skips:

```json
"finish": ["summon minecraft:ravager ^ ^ ^-2"]
```

A boss from a plugin works the same way, here one of BossStage: `"finish": ["execute positioned ^ ^ ^-2 run boss spawn boss_beast"]`. The script writes commands of plugins so that the pack also loads without the plugin, and `check` names them.

## Make your own

You need Python 3.10 or newer with numpy and Pillow, and a clone of the kit:

```
python scripts/cutscene_kit.py moves scene.json --target 43 76 -33 --size 34 --moves reveal,orbit,approach --map spawn.schem
python scripts/cutscene_kit.py preview look.jpg scene.json --map spawn.schem
python scripts/cutscene_kit.py pack out scene.json
```

`--map` is a WorldEdit file of the place (`//copy`, `//schem save spawn`). With it the script looks for sides with a clear view and leaves out moves that would fly through blocks; without it grey boxes stand for the targets in the preview.

Or tell your assistant: "Make a flight around our castle at 120 80 -40 with the name of the server at the end." All fields of the JSON file are in `references/cutscenes.md`.

## Tested

Paper 1.21.11 build 133 with the vanilla 1.21.11 client and three bots:

- New players are sent into the tour. Two who joined during a tour waited and then saw the next one together.
- Three players in three different scenes and two worlds at once. After `/reload`, and after a restart in the middle, all had their place and game mode back and nothing was left in the world.
- Two players watched the boss together; one skipped, the other saw the end. Creative flight came back, also to a player who left the server in the middle. A cut over 135 blocks waited in the dark.
- The tour from start to end, started with `/trigger welcome`. Vietnamese letters in title and caption.
- The boss up to the picture with his name. All commands passed the parser of 1.21.11.

The film on the website shows excerpts, recorded in slow motion and played at normal speed. The part of the boss who walks past comes from an earlier recording of the same shot, slightly enlarged because the black bars were thicker then.

Not seen in the game yet: the present roar, the last push towards the boss, the cut back to the player and the boss who stays (they were checked in the preview, by the parser and by tests); the Mojang server without Paper; a slow connection. Nobody has listened to the sounds.

## Limits

- Mira and the boss are real entities: everybody nearby sees them. A scene with actors therefore plays once at a time on one spot. Whoever comes later waits for its end.
- The black bars and titles grow with the player's GUI scale: 8 percent of a Full HD screen each at scale 3, 10 at Auto.
- Without the resource pack there are no fades and bars, and one empty boss bar stands at the top.
- Flight that a plugin gives in survival has to be given again. Whoever was riding gets off.

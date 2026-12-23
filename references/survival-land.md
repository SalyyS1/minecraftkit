# Survival land behind the spawn

A wish for a survival server ("sv sinh tồn", "SMP") needs two things: a beautiful spawn, and a land to live in. This page is about the land.
It is made by `scripts/mckit_land.py` in plain data packs, for Paper and the Mojang server, 1.21.11 and 26.3. No plugin is needed.

## What the player experiences

1. The first join arrives at the spawn map, in adventure mode. Nobody can dig or place there, no monster appears, the sky stands at the hour of the theme.
2. The gate "Sinh Tồn" / "Survival" leads to a safe random place in a natural land with caves, villages, Nether and End. The player is in survival mode there and gets three short lines that explain everything.
3. `/trigger NAMESPACE.spawn`, or a click on the line in the chat, leads back after 5 seconds of standing still. Moving stops it, so does a hit. Within 10 seconds after a fight it does not start.
4. The gate remembers where each player left and leads back there, also into the Nether or the End.
5. A death without a bed leads to the spawn map. With a bed the player wakes up at the bed, in survival mode.
6. Items, experience and effects are never touched. Whoever falls off the spawn map is set back on the arrival point.

## Settings in mckit.json

| Write | What it does |
|---|---|
| `"land": true` | on, with the normal values. `mckit new` writes it when the wish names survival |
| `"land": false` | off: only the spawn map, as for a lobby |
| `"land": {"radius": 5000}` | newcomers are spread up to this many blocks from the middle, in x and z. Normal 2000, from 200 |
| `"wait": 5` | seconds to stand still before the way back |
| `"fight": 10` | seconds without a hit before the way back starts. 0 switches the rule off |
| `"places": 16` | places that are found beforehand, from 2 to 60. Take more than the number of friends who join on the first evening |
| `"gates": {"Any label": "land"}` | another gate that leads there. A target the user wrote for the gate Survival always wins |

## Which world is what

| World | Is | Why |
|---|---|---|
| `minecraft:overworld` | the land | portals of the Nether always lead to the overworld; phantoms, traders, patrols and raids exist only there |
| `minecraft:the_nether`, `minecraft:the_end` | as in the game | |
| `NAMESPACE:spawn` | the spawn map, empty around it | its own dimension type (hour, sky, beds only for the eye) and its own biome without any creature |

Files on disk since 26.1: `world/dimensions/NAMESPACE/spawn/region` on every server. Up to 1.21.11 Paper keeps the map in `world_NAMESPACE_spawn/dimensions/NAMESPACE/spawn/region`, beside the main world, and does not look for it anywhere else. When `level-name` is not `world`, that folder starts with the other name.
The Mojang server had it inside the main world in the old days too: `world/dimensions/NAMESPACE/spawn/region`.

`server.properties`: `level-type=minecraft:normal`, `generate-structures=true`, `gamemode=adventure`. The mode for the land is set by the data pack, for each dimension, every tick, and only for players in survival or adventure. The team in creative or spectator is left alone.

## A new map on a running server

`mckit ship --server` replaces only the folder of the map. The land with everything that players built stays; the old map is kept in `old-worlds/`.
A finished server that was made earlier without a land has an empty main world. The tool stops when players have been in it: ask the user, rename the folder `world`, run it again.

## Own functions in extra/

In a project with a land, `minecraft:overworld` in the functions of the project means the map: the build writes `NAMESPACE:spawn` instead. A function for the land starts with the line

```mcfunction
# land
```

and stays as it is. Functions that run from `tick`, `load` or `schedule` run in the dimension of the map, because the game takes the world of the world spawn for them. The remote console (RCON) speaks for the overworld. When in doubt write `execute in ...`.

## For the team

| Command | What it does |
|---|---|
| `/execute as PLAYER run function NAMESPACE:land/enter` | like the gate; only from the spawn map |
| `/execute as PLAYER run function NAMESPACE:land/home` | to the arrival point at once |
| `/scoreboard players reset PLAYER NAMESPACE.land_world` | forgets the place: the gate gives a new random one |
| `/data get storage NAMESPACE:land places` | the places that are ready for newcomers |
| `/execute in minecraft:overworld run worldborder set 6000` | a border around the land. Newcomers are spread inside it, as long as its middle is 0 0 |

## Limits, to be told

- Anybody can break and take in the land. For claims add a plugin such as GriefPrevention or Lands.
- `/home`, `/tpa` and shops are not part of it: EssentialsX does that. Then its `/spawn` and the first-join spawn must be off, or be set at the spawn map.
- Players can hit each other everywhere, also at the spawn.
- The End exit portal leads to the bed, or without a bed to the spawn map. That is the rule of the game.
- After a death the gate leads to the last place where the player left with `/trigger`, or to the first place. It does not lead to the lost items.
- The clock is one for all worlds. The spawn only looks as if the hour stood still.
- Making new ground stops the whole server for a moment, half a second and more for each place; that is how `forceload` works in the game. So places are found while nobody is on the server, and with players on it only when less than a quarter is left. In the first minute of a new server a newcomer may see "Looking for a safe place" for some seconds.
- `mckit deploy` puts one world folder on a server and does not know the land. Copy the folder of `ship --server` instead.

## Pitfalls that really happened

| Seen | Reason and answer |
|---|---|
| New players stand in the overworld at 0 0, inside stone, although the world spawn is in the dimension of the map | Paper 1.21.11 uses the world spawn of another dimension after a death, but not for the first join. The pack moves every player who has never left the server before (`leave_game` is 0) |
| Players appear at the bottom of the map dimension after a death | same server, the ground was not loaded yet. The pack sets them on the arrival point in the first ticks |
| The map is missing, the dimension is empty | the region files lie in the main world on Paper. They belong into the folder beside it |
| No monsters in the land either | `spawn_mobs` was switched off for the spawn. On the Mojang server a game rule holds for every world: use a biome without creatures |
| The day stands still in the land | same with `advance_time`: give the dimension type a fixed hour instead |
| A return leads into a wall | someone built there. The ground is loaded and looked at first; the nearest free place counts, then the surface, then a new place |

## Test it

Without the game, on your own test server with `online-mode=false`:

1. `python scripts/mckit.py try --smoke` checks that the map has its own dimension, is the arrival point, and that places in the land are ready.
2. `python scripts/test_player.py stay Anna --respawn --for 120` joins. In the console: `data get entity Anna Dimension` must say `NAMESPACE:spawn`, `data get entity Anna playerGameType` must say 2.
3. Set the player into the light of the gate: `execute in NAMESPACE:spawn run tp Anna X Y Z`. Now the dimension is `minecraft:overworld` and the mode is 0.
4. `kill Anna` leads back to the map.

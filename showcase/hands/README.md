# River Guard arms and crates

Five weapons that move in first person, and a crate that falls, shakes and bursts. Plain Minecraft Java 1.21.11: one resource pack, one data pack, no mod, no plugin.

## Install

1. Copy `hands-datapack.zip` into `world/datapacks` and **restart the server once**. The weapons use an own enchantment and own damage types; the game reads those at the start only.
2. Give `hands-resourcepack.zip` to the players (`resource-pack=` in `server.properties`, or the folder `resourcepacks`). Without it every weapon looks like a stick.

Another server resource pack: merge the folders. The only shared file is `assets/minecraft/font/default.json` (the little pictures for loaded shots); put the entries of both files into one list.

## Weapons

`/function hands:give/all`, or `give/pistol`, `give/crossbow`, `give/lance`, `give/halberd`, `give/daggers`.

| Weapon | Left click | Right click | Feel |
|---|---|---|---|
| Flintlock pistol | reload | fire | one ball, hits at once up to 48 blocks, less damage beyond 24; paper cartridge, ramrod, hammer |
| Repeating crossbow | reload | hold: six bolts, two a second | real arrows; the left hand pumps the slide |
| Lance | thrust | ride and hold: damage from speed, throws riders off | made of the game's own spear parts, no function runs while you ride |
| Halberd | cut, then thrust | hold, let go: blow to the ground, three seconds of rest | reaches 4.6 blocks, but not closer than 1.2 |
| Twin daggers | right, left, then both with a leap forward | - | reaches 2.6 blocks, three blows a second |

Sneak and left click: a look at the weapon (halberd and daggers: two seconds after the last blow at the earliest). The number of loaded shots is stored in the item, so it survives a chest, a trade or a death.

## Crates

| Command | What |
|---|---|
| `/execute as NAME run function crate:key/river` | a key that opens the River Crate in front of the player, anywhere |
| `/function crate:key/pier` | a key for the Pier Crate |
| `/function crate:place/pier` | puts up the station of the Pier Crate where you stand |
| `/function crate:remove` | takes the nearest station away |
| `/function crate:preview/river` | all prizes with their chances |

Key in the hand: right click opens, sneaking right click shows the chances. At a station: right click opens, left click shows the chances. Sneaking during the show jumps to the prize.

The prize is drawn and noted down in the moment the key is taken. It floats above the crate for two seconds, then it leaps into the hand. If he leaves, or the server stops or reloads in the middle, he gets it when he is back, once.

## Change it

`weapons.json` and `crates.json` hold every number, name, prize and chance. With MinecraftKit:

```
python3 scripts/hands_kit.py pack weapons.json out
python3 scripts/crate_kit.py check crates.json
python3 scripts/crate_kit.py pack crates.json out
```

`check` stops with a clear sentence if the chances do not add up to 100. All settings, and how to make an own weapon: `references/weapons-in-hand-and-crates.md`.

## Tested

Paper 1.21.11 with a real client. In one session with exactly these packs: every weapon drawn, used and looked at, the lance also from the saddle (one husk lost 14 health, a second one 15 and 9 in two hits, thrown back about four blocks). Crates in the same session: full show, skip, `/reload` in the middle, a player who left before the prize landed, two crates at once. Each key gave exactly one prize.

Seen in earlier sessions with earlier builds, not repeated since: leaving between landing and payment, the station with both buttons, bolts at point blank, at a wall and 6000 blocks from the centre of the world, a weapon put away in mid-reload, the settings `spread`, `lore`, `color`, `recolour` and `feed`.

Server time: 3 to 10 ms a tick on average on a busy machine, single ticks up to 103 ms, one of 0.8 seconds in the first minute.

Not tried: the plain Mojang server, two real people fighting, many players at once. In the film of the web page the legendary prize was set by hand; its real chance is 2 %.

## Limits

- A blow or a shot starts after one trip to the server and back. Above about 150 ms of ping it feels late; only the wind-up of the halberd and the lowering of the lance start at once.
- Everybody near a crate sees it. To keep a show private, open it in a room of its own.
- Other players see one dagger, not two.
- The look at a weapon starts with a left click: if somebody stands in reach, it also hits him.
- The sounds are sounds of the game, chosen by name. Change them per scene in `weapons.json`, for example `"sounds": {"fire": [[0, "entity.generic.explode", 0.6, 1.8]]}`.
- `/reload` is enough for new prizes, but new weapons need a restart.

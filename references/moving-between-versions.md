# Moving to Another Minecraft Version

For servers, worlds, data packs and resource packs that go from one version to another, and for "since the update nobody can join". Numbers
and behaviour were read from Mojang's own files and tried on the official servers of 1.21.11, 26.1.2, 26.2, 26.3 and 26.4.1 on 23 December 2026.

| Tool | What it does |
|---|---|
| `mc_versions.py which "WORDS"`, a folder, a log, a pack or an address | which version is meant or runs there |
| `mc_versions.py needs 26.3` | Java, world folders, state of Paper, proxy, phones, what breaks on the way |
| `server_setup.py upgrade FOLDER --to 26.3` | a server folder. Alone it only looks and says what is missing; `--accept-eula` tries it on a copy with a test player; `--swap` changes the real one after the owner's yes; `--back` |
| `mckit.py version 26.3` | a MCKit project, forth and back |
| `pack_port.py all PACK` | one zip of a finished pack for every version from 1.21.11 on |
| `official_server.py check PACK --mc 26.3 --accept-eula` | the game itself says what it does not understand |
| `mckit.py check --deep` | the same for a MCKit project |

## 1. What they say, what to do

| They say | Do |
|---|---|
| "cập nhật lên bản mới giúp mình", "update my server" | chapter 3, in that order. The version is 26.3, not the newest number: say why in one sentence |
| "lên 26.3 rồi mà không vào được", "since the update nobody can join" | ask for nothing: read `logs/latest.log`, then chapter 4 |
| "lùi về bản cũ", "go back" | chapter 6, `server_setup.py upgrade FOLDER --back` when it was moved that way. First sentence: a world that was opened by 26.x can only come back from a copy |
| "datapack không chạy nữa", "kill effect mất rồi" | chapter 5: it loaded and does nothing. `pack_port.py all`, then try each thing once |
| "texture bị mất hết", "all packs are off" | an old shader in one pack: `pack_port.py all`, or take that pack out |
| "bạn mình vào được, mình thì không" | the player's own game has another version: row 1 of chapter 4 |
| "chơi 26.4 được chưa" | as a trial on a copy, until Paper calls it stable: `mc_versions.py needs 26.4.1` |

Never ask "which version do you have?". Look: `mc_versions.py which FOLDER`, or `which play.example.com`.

## 2. Which version

| Situation | Take |
|---|---|
| a new server | **26.3**: Paper is stable and supported, and it is what most Paper servers run |
| an old server with paid plugins that name only 1.21.11 | stay on 1.21.11, say that it has had no support since 15 June 2026, move when the last plugin has moved |
| the owner wants the newest thing | 26.4.1 on a copy, never for a world people care about while Paper is alpha |
| older than 1.21.11 | go to 1.21.11 first only when a plugin needs it; Paper takes older worlds in one step, on a copy |

26.4 and 26.4.1 have different protocol numbers: a player with one cannot join a server with the other.

## 3. The way up, in the order that keeps the world

1. **Say what will happen**: the server is off for a while, players need the same version of the game, there is no way back but the copy.
2. **Find out what is there**: `mc_versions.py which FOLDER` for version, software and world. A line that begins with "The world" is a warning: stop there.
3. **Stop the server, then copy the whole folder** to another place. A copy of a running server is damaged. Open the copy once: it is a backup only when it starts.
4. **Java 25** for everything since 26.1. Name it in the start file. Two Java versions beside each other are fine.
5. **Plugins**: for each jar the newest file *for that version*. A plugin without one stays out of the trial; write it down. Keep the old jar and its settings folder.
6. **Own data packs and resource packs**: `pack_port.py all PACK`. The new zip works on the old server too, so it can be swapped in before the update.
7. **Start the copy on another port with the new version** (`server-port=25566`, `online-mode=false`, `white-list=false`, reachable from this computer only). Paper waits 30 seconds before it rebuilds a world from before 26.1. Do not stop it then.
8. **Read the log** from the top: first `ERROR`, then every line with the name of a plugin or a pack.
9. **Go in with a test player** and try each thing once: join, die, open the menu, buy, claim, use a portal, start each effect. A pack that loads is not a pack that works.
10. **Agree on a day with the players**, repeat steps 3 to 8 with the real server, set the whitelist, open the port again.
11. **Keep the copy** for at least two weeks. Everything built after the move is lost when you go back to it.

For a server folder on this computer `server_setup.py upgrade` does steps 2 to 9: first without a switch, tell the owner what it found; then `--accept-eula`;
then, on the agreed day, `--swap`. The old folder is renamed and stays; `--back` puts it in its place again, with the world of that moment. On a rented
server do the steps through the panel: its backup button is step 3 only when the backup can be downloaded.

### What the first start of 26.x changes on the disk

| | up to 1.21.11 | from 26.1 on |
|---|---|---|
| overworld | `world/region` | `world/dimensions/minecraft/overworld/region` |
| Nether, End | `world_nether/DIM-1`, `world_the_end/DIM1` (Paper), `world/DIM-1` (Mojang) | `world/dimensions/minecraft/the_nether`, `the_end` |
| own world `a:b` of a data pack | `world_a_b/dimensions/a/b` (Paper), `world/dimensions/a/b` (Mojang) | `world/dimensions/a/b` |
| players | `world/playerdata`, `stats`, `advancements` | `world/players/data`, `stats`, `advancements` |
| scores, forced chunks, game rules, border, clocks | `world/data`, `level.dat` | `world/data/minecraft`, one file each |

Every backup script, map renderer and "copy only the world" note has to know both.

## 4. Nobody can join, or it does not start

Read the message, not the story. The words are those of the game and of Paper.

| Message | What it means | Repair |
|---|---|---|
| `Outdated client! Please use 26.3`, `Incompatible client! Please use ...` | the player's game has another version | in the launcher: New installation, choose that version. For many old players: ViaVersion on the server, and ViaBackwards for older ones |
| `Outdated server! I'm still on 1.21.11` | the player's game is newer | play with the server's version, or update the server by chapter 3 |
| `You are not whitelisted on this server!`, `not white-listed`, after the update | since 26.3 a new `server.properties` has `white-list=true` | `whitelist add NAME` for each friend, or `white-list=false` when everybody may come |
| `UnsupportedClassVersionError`, `class file version 69.0` | Java 21 started a server that needs Java 25 | put Java 25 into the start file |
| `Failed to load datapacks, can't proceed with server load` | a data pack of the old form; since 26.3 one is enough | look some lines up for `Errors in element`, then `pack_port.py all` for that pack. Not `--safeMode`: it starts without any pack, and a world of that pack is then missing |
| `Failed to load registries due to errors`, `Overworld settings missing` | the same, mostly a dimension or a biome of a pack | as above |
| `World storage migration is required during startup` | Paper waits 30 seconds, then it rebuilds the world | wait. It is no error. Without a copy: stop within the 30 seconds and make one |
| `Attempted to load chunk saved with newer version of minecraft! 5023 > 4671` | the world has already been opened by 26.3, the server is older | start the newer version again, or take the copy |
| `NoSuchMethodError`, `NoClassDefFoundError: org/bukkit/craftbukkit/v1_21` in the name of a plugin | the plugin uses the inside of the old server | its file for the new version, otherwise take it out |
| the loading picture ends with "Failed to load resource pack", all packs are off | a shader in the old language in one pack | `pack_port.py all`; the game's log names the file after `Caught error loading resourcepacks` |
| the server is up, the address does not answer | the firewall or the panel still points to the old port or to the trial | compare `server-port` with the address; a second server may hold the port |
| players come in through a proxy and are thrown out | the proxy does not know the version | Velocity 4.2.0 or newer for 26.3, 4.4.1 for 26.4.1; it needs Java 25 |
| friends on phones cannot join | Geyser speaks 26.3 | ViaVersion on older servers, ViaVersion and ViaBackwards on 26.4.1 |

`server_setup.py check latest.log` finds most of these rows by itself.

## 5. What changed in packs

`pack_port.py` translates everything in this chapter unless the last column says otherwise. Its report names what is left with the file and the line.

| Since | Written for 1.21.11 | Now | What happens without it |
|---|---|---|---|
| 26.1 | `time query daytime` | `time of minecraft:overworld query minecraft:day` | the function is dropped when it is loaded |
| 26.1 | `time set 6000`, `time add 8` | `time of minecraft:overworld set 6000` | works, but it means the clock of the world it is run in; a world without `default_clock` has none |
| 26.1 | `time query day`: number of the day | `time of minecraft:overworld query minecraft:day repetition` | **no error**: the old words now give the hour, and a daily gift is given all the time or never |
| 26.1 | dimension type, timeline | `has_ender_dragon_fight`, `default_clock`; `clock` | the server does not start |
| 26.1 | `oak_sign`, `white_banner` without `rotation` | they face the other way: write `[rotation=0]` | signs show their back |
| 26.1 | block tag `#minecraft:dirt` with grass, mud, moss | `#minecraft:substrate_overworld`; the item tag has no successor | checks for ground fail. **Item tag: name the blocks yourself** |
| 26.1 | text that shows a value: `{"nbt": "name", "storage": "my:data"}` | text needs `"interpret": true`, a number `"plain": true` | **no error**: players see `"Ruby"` with the quotation marks, numbers get another colour, and a HUD made of picture letters slips to the side |
| 26.1 | `villager.3` as a slot | `mob.inventory.3` | the line is dropped |
| 26.2 | entity condition `{"type": ..., "type_specific": {"type": "player", ...}}` | `{"minecraft:entity_type": ..., "minecraft:type_specific/player": {...}}` | loads on 26.2 and **never comes true**: kill effects, clicks, sneaking are dead |
| 26.3 | `"condition": "minecraft:x"`, a list of conditions | `"type": "minecraft:x"`, `{"type": "minecraft:all_of", "terms": [...]}` | the server does not start |
| 26.3 | `"function"`, `"functions"`, `"conditions"` in loot | `"type"`, `"modifier"`, `"condition"` | the server does not start |
| 26.3 | `{"Name": ..., "Properties": ...}` of a block, in files and in commands | `{"id": ..., "properties": ...}` | a display without a block. `.nbt` and `.schem` files keep the old form, the game converts them |
| 26.3 | advancement: `"entity": {"type": ...}`, `recipe`, `block` | full `entity_properties`, `recipes`, `blocks` | the advancement is dropped |
| 26.3 | component `swing_animation` | `attack_animation` and `interact_animation` | the item is refused. **A path that reads it: by hand** |
| 26.3 | biome with `spawners` | attribute `gameplay/natural_mob_spawns` | no creatures |
| 26.3 | sign with a command | also `allow_op_features:1b` | a click does nothing |
| 26.3 | trim material `asset_name`, atlas `armor_trims` | `palette_id`, pictures in `textures/palettes/` | armour without its colours. **Light that wanders over worn armour stands still** |
| 26.3 | `noise_settings`, `density_function`, carvers | another form | **not translated**: get that pack for the new version from its author |
| 26.3 | shaders with `#moj_import` | another language, `shader_port.py` | the player loses *all* packs. **Shaders the kit did not make are left out** |
| 26.4 | sound `minecraft:intentionally_empty` in `consumable` | leave `sound` out | the item is refused |

What did not change: names of blocks, items and game rules, dialogs, structures in `.nbt`, `item_model`, `equippable`.

### One zip for all versions

`pack_port.py all PACK` leaves the old files where they are and puts folders beside them: `from-26.1`, `from-26.2` and so on, each with only what differs from
that version on, `until-1.21.11` with what newer games must not see. `pack.mcmeta` names the range of each folder. The game takes every folder whose
range fits; a later one lies over an earlier one.

- An overlay replaces a whole file. To change a translated pack, change the pack from before and translate it again.
- It begins at 1.21.11. For older versions keep the pack that was made for them.
- The zip grows by 1 to 70 percent.

### Loaded is not working

| Trap | How to notice |
|---|---|
| a trigger that never comes true | nobody sees it in a log. Do the thing once with a player |
| `time query day` with its new meaning | the number stays below 24000 and changes all the time |
| a macro line with an old field inside `$(...)` | `pack_port.py` says "macro"; compare that line with the table above |
| a score that other packs read as "day" | write it down once, look at it on the next day |

## 6. Going back

| What | How |
|---|---|
| a data pack or resource pack | keep the file from before; a zip from `pack_port.py all` runs on both sides |
| a plugin | the old jar **and** its old settings folder together |
| the server from 26.4.1 to 26.3, from 26.3 to 1.21.11 | only from the copy. A world cannot go down: chunks are "saved with newer version", from 26.1 on the folders have moved too |
| somebody has already built for a week on 26.3 | cut the new buildings out as `.schem` or structure files with the *newer* server, go back to the copy, paste. Blocks that the old version lacks are missing there |

## 7. When a new Minecraft version comes out

For whoever maintains the kit or wants to try the new version on the first day.

1. `sync_minecraft_versions.py --releases` brings the numbers and the state of Paper; the lines for what breaks are written by hand.
2. `sync_minecraft_versions.py --names REPORTS VERSION` takes the new blocks, items and sounds out of the reports of the official server.
3. Read the breaking changes, then trust the game and not the article: the change log of 26.3 calls a field `palette`, the game wants `palette_id`; the one of 26.1 writes `repetitions`, the command is `repetition`.
4. Add the rule to `pack_port.py` with a line in its test, run every pack of the kit through `pack_port.py all` and `official_server.py check --mc all`.
5. `tests/pack_plays_e2e.py --accept-eula` lets two pretended players kill, buy, sit down and watch a scene on every version and compares.

## 8. Mistakes that really happened

- **The trial server was open to everybody**, `online-mode=false`, with a copy of the real ranks. Bind it to `127.0.0.1`.
- **The copy was made while the server ran**: region files from two different moments. Stop first.
- **"It starts" was reported as done.** On 26.2 all kill effects were dead, and the log had three lines about it that nobody read.
- **A pack was repaired by raising the number in `pack.mcmeta`.** The number does not translate anything; it only takes away the warning.
- **Two packs replaced the same file** and only one was translated. The one that loads later wins on every version.
- **The world was opened once with 26.3 "to have a look"**, then with 1.21.11 again. That world is gone; the copy was from the evening before.

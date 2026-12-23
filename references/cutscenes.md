# Cutscenes and camera flights

`scripts/cutscene_kit.py` turns one JSON file into a data pack for plain Minecraft Java 1.21.11 (Paper too), plus a small
resource pack for fades, black bars, skins and models. No mod, no plugin. One player, a group or the whole server watches;
other players can watch other scenes at the same time.

## From one sentence to a scene

1. Find the place: the middle of the thing as `X Y Z` and its largest side in blocks. Ask the user or read the map report.
2. `cutscene_kit.py moves scene.json --target X Y Z --size N --moves reveal,orbit,approach` writes a scene that works.
   With `--map place.schem` each move takes the side, height and distance with a clear view and little empty sky. A move that
   has no clear way is left out and the script says why. Always give the map when there is one.
3. Add titles, captions, sounds, actors. Keep the shots few: three to five, each with one idea.
4. `cutscene_kit.py preview look.jpg scene.json --map place.schem` and **look at the picture**. It shows the film with
   blocks, models, bars and texts, the path from above and a timeline. Fix what is hidden, cut off or empty. Without a map
   grey boxes of the given size stand for the targets, except where an actor stands. `--gui 3` or `2` shows it for players with a smaller interface.
5. `cutscene_kit.py pack OUT scene.json`. The data pack goes into `world/datapacks`, the resource pack to the players.
6. In the game: `/function NS:check/ID` near the place names the seconds in which the camera is inside a block.

| Command in the game | Effect |
|---|---|
| `/function NS:play/ID` | the player who runs it watches alone |
| `/execute positioned X Y Z run function NS:near/ID` | everybody within `radius` (32) watches together |
| `/function NS:all/ID` | the whole server watches together |
| `/function NS:stop`, `NS:stop_all` | out of the scene, one player or everybody; `stop_all` also removes actors who stayed |
| `/function NS:forget/ID` | this player may see the first showing again |
| `/function NS:uninstall` | before the data pack is deleted |

## The file

```json
{"namespace": "tour", "scenes": {"welcome": {
  "start": ["first_join", "trigger"],
  "shots": [
    {"move": "reveal", "target": [0, 66, 0], "size": 26, "side": "south"},
    {"seconds": 5, "from": [0, 55, 21], "to": [1, 55, 19], "look": "mira", "ease": "out"}],
  "titles": [{"at": 1.4, "text": {"en": "Spring Island", "vi": "Đảo Xuân"}, "sub": "one of four", "for": 3.5}],
  "captions": [{"at": "2+1", "who": "Mira", "text": "Hạt giống hoa để mình lo."}],
  "actors": {"mira": {"skin": "mira.png", "slim": true, "at": [8, 53, 12],
    "do": [{"at": "2+0", "walk": [[3, 53, 15]]}, {"face": "camera"}]}}}}}
```

Only `shots` is needed. **Times** are seconds, or `"2+0.5"`: half a second into shot 2. Prefer the second form; it stays right
when a shot gets longer. **Texts** are a string, `{"en": ..., "vi": ...}` or a text component.

| Scene | Default | Meaning |
|---|---|---|
| `world` | overworld | dimension of the coordinates |
| `place` | `world` | `here`: all coordinates are relative to where the scene is started, turned with the caller. x is left, y up, z ahead |
| `start` | only by command | `first_join`, `trigger` (players type `/trigger ID`), `{"near": [x, y, z], "radius": 8}` once per player |
| `skip` | true | sneaking ends the scene for that player |
| `bars`, `fade`, `fade_color` | true, 0.4, black | black bars; seconds of the fades, or `[0.4, 0]`: dark at the start, a hard cut back to the player; both need the resource pack |
| `leave_at` | where he was | `[x, y, z, yaw, pitch]` for everybody afterwards |
| `doubles` | false | a figure with skin and armour of every viewer stays where he stood, except within 3 blocks of the camera path or in the way of an actor |
| `finish` | | commands that run once at the end, also when all skip or leave: bring the real boss here, see below |
| `share` | false | let scenes with actors overlap on the same spot |

| Shot | Meaning |
|---|---|
| `seconds` | length; default 5 |
| `from`, `to` or `path` | points, or `{"pos": ..., "look": ..., "at": 2}` for a point with its own look or time |
| `look` | a place, a list of places passed on the way, `[yaw, pitch]`, or the name of an actor who is followed (`look_height`) |
| `ease` | `inout` (default), `in`, `out`, `linear` |
| `zoom` | `1.5` or `[1, 1.5]`: goes closer to the target. The field of view belongs to the client; distance is the only lens |
| `fade` | true or seconds: this cut goes through black |
| `move`, `target`, `size`, `side`, `turn` | a named move; `side` is where the camera stands (`south`, `north-east`, degrees) |
| `height`, `distance` | for a named move: blocks higher, and a factor (1.25 is a quarter farther away) |

| Move | Good for | Remember |
|---|---|---|
| `reveal` | the first look at a landmark | starts at its foot, rises, pulls back |
| `orbit` | a tower, a statue, a boss | `turn` 60 to 120 degrees; a full circle bores |
| `flyover` | a town, an island | shows roofs, not doors |
| `approach` | a door, a face, the end | add the title in its last third |
| `dolly` | a street | `target` = middle of the street at the ground, `size` = its length |

Other lists: `sounds` (`sound`, `volume`, `pitch`, `pos`), `particles` (`particle`, `pos`, `spread`, `count`, `for`, `every`),
`commands` (`run`, `as`: `server` or `viewer`), `shakes` (`for`, `power`; 0.5 is a step, 1.2 a roar). `pos` may be an actor.

**Actors.** `at`, `face` (yaw, place or `camera`), `from`, `until`, `name`, and either `skin` (a 64x64 `.png` beside the JSON,
a texture id or a player name), `slim`, `pose`, `hold`, `offhand`, `wear`, or `model`: a `.bbmodel`. The list `do` holds steps
with `walk`, `speed`, `face`, `pose`, `hold` or `clip`. A step without `at` begins when the one before is over. A clip that
ends goes over into `idle`. `"stay": true` leaves him standing at his last place when the scene is over, until the next showing
or `NS:stop_all` (a model also until `/reload` or a restart). For a fight summon the real mob with `finish` instead.

## The film ends and the fight begins

Commands of plugins work in `finish` and in `commands`. The server reads functions before it starts the plugins, and one unknown command
makes it drop the whole file; only the log says so. So the kit writes such a line as `function NS:plugin {run:"..."}`, a macro that is
read only when it runs. `check` and `pack` name every command that is not vanilla: ask the user whether that plugin is installed.

An entrance for a boss of BossStage (`boss-craft.md` names the plugin, the bosses and their models). `boss_slime.bbmodel` lies next to it:

```json
{"namespace": "bossintro", "scenes": {"entrance": {
  "place": "here", "fade": [0.4, 0],
  "shots": [
    {"seconds": 3, "from": [0, 3, -5], "to": [0, 2.2, -1], "look": "boss", "ease": "out"},
    {"seconds": 3.5, "move": "orbit", "target": [0, 1.2, 8], "size": 5, "side": "north", "turn": 80},
    {"seconds": 3, "from": [1.5, 1.2, 2], "to": [0.9, 1.4, 3], "look": "boss", "look_height": 0.6, "ease": "out"}],
  "titles": [{"at": "3+0.3", "text": {"en": "King Glup", "vi": "Vua Glup"}, "for": 2.4}],
  "actors": {"boss": {"model": "boss_slime.bbmodel", "at": [0, 0, 8], "face": 180}},
  "finish": ["execute positioned ^ ^ ^8 rotated ~180 ~ run boss spawn boss_slime"]}}}
```

- `/execute positioned X Y Z rotated 0 0 run function bossintro:near/entrance` starts it. The boss comes 8 blocks ahead of that place.
- `^ ^ ^8` in `finish` is the same place as `[0, 0, 8]` of the actor. A bare `boss spawn boss_slime` puts him on top of the players.
  With `"place": "world"` write coordinates: `execute positioned 0.5 64 40.5 run boss spawn boss_slime`.
- The actor vanishes when the scene is over and the real boss takes his place, so leave out `"stay"`.
- The server gives the command, also with `"as": "viewer"`. A plugin command that only a player may type needs its console form.
- `op`, `kick`, `whitelist`, `stop` and the like need `function-permission-level` 3 or 4 in `server.properties`. Do not raise it for a film.

## What makes it look directed

- **One idea a shot**: where are we, who is there, what happens, back to the player. A cut needs a new angle or a new size.
- **Something close and something far.** A gate, a branch or a roof edge that slides past gives depth and speed.
- **Rest.** Slow is 1 to 4 blocks a second near people, up to 12 over a town. Let the last half second of a shot stand.
- **Titles stand in the middle of the screen.** Show the action without text and the name in the calm shot after it. Aim lower
  than the face (`look_height`), so that the letters fall on chest or legs.
- **Show where a thing stands.** A tower against empty sky says nothing. Put the camera on the outer side, 6 to 10 blocks higher,
  with the town behind it: `"side": "east", "height": 8`.
- **End in the player's own eyes.** Last point = his feet + 1.62, last look = his view, `leave_at` = the same place. Nobody
  notices where the film ends.
- **A boss scene ends on the boss**: a slow push towards his face, then `"fade": [0.4, 0]` and `"stay": true`. The player is back
  in his own body and the boss still looks at him.
- A first tour: 15 to 25 seconds, always with `skip`. A boss: 8 to 15.

## How it plays

The viewers become spectators of one invisible `item_display`. The table comes from a simulation of the client code of 1.21.11
with late packets; the first row was also recorded on a real server and filmed:

| Way to move the camera | Result |
|---|---|
| `tp` every tick, `teleport_duration:3` | smooth; a packet that is late by 1.5 ticks cannot be seen |
| the same with 0 or 1 | jumps with every late packet |
| `tp` every 10 ticks, duration 10 | even inside a stretch, a kink at every end |
| armour stand, mannequin | also 3 ticks, but the client adds eye height and the steps below stay |

- **Angles are sent in steps of 1.4 degrees**, which shakes in slow pans. The packet that is sent when the ground state of an
  entity changes carries exact numbers. `tp` sets it to true, so the pack sets `OnGround:0b` after every second `tp`.
  Recorded: 286 of 287 camera packets were exact; without it the simulated pan was thirty times rougher.
- **A hard cut** needs `teleport_duration:0` one tick before the jump: movement is sent before entity data.
- `/spectate` in the tick of the `summon` does nothing: the client does not know the camera yet. The pack waits four ticks.
- A cut of more than 80 blocks needs new chunks. The scene goes through black and its clock waits until the place is loaded.
- Fades and bars are letters of an own font in the action bar and in a boss bar. Titles stay free. Without the pack
  players see no boxes, only no fades.
- Each bar is 28 GUI pixels, so **bars and titles grow with the player's GUI scale**: 8 percent of a Full HD screen at scale 3,
  10 at Auto, 12 in a small window. Keep faces out of the outer eighth.

Place, game mode and flight of a viewer lie in the world's storage. They are given back at the end, on skip, after `/reload`,
and when somebody who left or a server that stopped comes back. Everything else is removed within two seconds.

## Limits to tell the user

- Viewers leave the world for the others, as spectators do: use `doubles`. The camera, sounds and particles of a scene reach
  only its viewers, but **actors are real entities and everybody near them sees them**. So a scene with actors plays once at
  a time on one spot. Whoever comes later waits, at most one showing, and then all who wait go in together. Without actors any
  number runs in parallel.
- A plugin that gives flight in survival has to give it again. Riding ends at the start.
- F1 hides fades, bars, titles and captions. F5 shows the camera from outside. Chat lines lie over the picture.
- Tried on Paper 1.21.11 with one real client and three bots: first join, waiting together, `/trigger`, three scenes in two worlds at
  once, `/reload` and a restart in the middle, a group, skipping, leaving and coming back, far cuts, `finish`,
  also with commands of BossStage and spark, `doubles`.
  **Not tried in a game**, only in the tests and the command parser: `stay`, the hard cut back to the player, no double near the
  camera path, starts with `near`. **Not tried at all**: the plain Mojang server, a slow connection. Try these on the user's
  server before you promise them.
- Players without the resource pack see one empty boss bar while the bars are on. Set `"bars": false` if the pack is optional.

## Pitfalls

| What happened | Do this |
|---|---|
| Grass and lantern posts filled the picture in low shots | run `check` with `--map`: it names blocks right in front of the lens |
| The boss was tiny in his own entrance | stay within twice his height; from the knee upwards he looks big |
| His name covered his face | let him roar without text, name him in the next shot, aim below the face |
| A golden cube pushed into the last shot | it was the helmet of a viewer's double; the pack now leaves none near the camera path |
| A tower stood alone in milky sky | `check --map` says so; go higher, look down, choose the side with the town behind |
| The recorded film stuttered although the game did not | record at `tick rate 5` and speed it up four times; fades, titles and models slow down with it. Turn the chat off first, its lines stay four times longer too |
| An effect of the clip flew through the camera | look at the preview at the moment of the hit and step back two blocks |
| The film ended and no boss came; the log said `Failed to load function` | a plugin command stood in a function of your own: give it to `finish`, which writes the macro line |
| `tp` to a whole number lands in the middle of the block | relative numbers: `positioned 0.0 0.0 0.0 run tp @s ~12 ~64 ~5` |
| `[Server: Running function ...]` stood in the film | `gamerule send_command_feedback false` and `log_admin_commands false`, on Paper in every dimension: `execute in ID run gamerule ...` |
| A player who had left the queue was pulled into the next scene | `return run execute as @a[...] run function` calls the function for the first player only. Write two lines: the `execute as`, then `return` |
| New players were sent into the tour in the loading screen | the pack waits three seconds after the first join |

Offline tests: `python3 -m unittest tests.test_cutscene_kit`. Examples: `showcase/cutscene/tour.json`, `boss.json`.

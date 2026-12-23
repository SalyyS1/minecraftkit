# AI Test Client

A real Minecraft client (1.21.11 or 26.3) that you, the assistant, look through and use: `scripts/ai_client.py`. It
draws what a player sees (packs, shaders, dialogs, models, fonts) and answers in plain text and small pictures. It works
without a screen on a Linux server and in a normal window on Windows, macOS and Linux desktops.

## Which test client

| You want to know | Use |
|---|---|
| Do commands, permissions, economy, ten players at once work | the protocol bot, [autonomous-bot-qa](autonomous-bot-qa.md): about 160 MB per bot, sees no pictures |
| How does it look, is the text readable, does the click work, does the pack load without errors | this client: 1.0 to 1.3 GB, one player |
| Is it fun, is it clear, does somebody who knows nothing find his way | a player who decides for himself, [player-with-a-mind](player-with-a-mind.md); he plays with this client |
| A quick look at a pack or map without a game | the preview scripts (`map_shots.py`, `dialog_render.py`, `model_shots.py`) |

`$KIT` is the folder of MCKit, the one with `SKILL.md`: `KIT="/path/to/minecraftkit"`, in PowerShell `$KIT = "C:\path\to\minecraftkit"`. Then the
commands run as they are printed, from any folder; those with `--project .` in the folder of the project. A shell that forgets variables between two calls gets the path itself. On Windows: `python` instead of `python3`.

## Once: get the game

```text
python3 "$KIT/scripts/ai_client.py" prepare --game 26.3          # says what is missing and how big it is
python3 "$KIT/scripts/ai_client.py" prepare --game 26.3 --yes    # downloads it
```

Take the version of the server. New projects have 26.3, older ones often 1.21.11: `minecraft` in `mckit.json` says it. Without `--game` it is 1.21.11.

Everything comes from the servers of Mojang and Fabric to the user's own computer, each file checked against its hash.
MCKit ships only its own small mod. **Ask the user before `--yes`**: using the game means accepting the Minecraft EULA.
About 120 MB for 1.21.11 and 150 MB for 26.3; music, sounds and most languages are left out (`--sounds`, `--lang de_de` add them). Files of another launcher
on this computer are reused. The Java it needs (21 for 1.21.11, 25 for 26.3) is used when it is installed, otherwise it comes from Mojang too (about 110 MB).
The list of sounds comes with it (small), so captions such as "Zombie groans" work without the sound files.
Linux without a screen needs `apt install xvfb libgl1-mesa-dri libglx-mesa0`. Linux on ARM is not possible: Mojang has no client for it.

### Which Minecraft version

| Case | What happens |
|---|---|
| `start --server X`, `play FILE` | the client asks the server and starts the same version |
| that version is not prepared yet | it says so: `prepare --game 26.3 --yes`, or `prepare --server localhost --yes`. About 150 MB, Java 25 on top when it is missing |
| no server given | 1.21.11; another one with `start --game 26.3` |
| the server runs a version without a client (26.1, 26.2, 26.4.1 ...) | it stops and names the versions it has. Test on a second server, or with ViaVersion and ViaBackwards and `--game` |
| two versions at the same time | `ai_client.py --name new start --game 26.3 ...`; every other command then also gets `--name new` |

All commands and answers are the same in every version. Each version keeps its own options and logs in its own folder.

## The loop

```text
python3 "$KIT/scripts/ai_client.py" start --server localhost     # 10 to 60 seconds; accepts the server's resource pack
python3 "$KIT/scripts/ai_client.py" command /shop
python3 "$KIT/scripts/ai_client.py" wait_for screen "Shop"
python3 "$KIT/scripts/ai_client.py" screen                       # every item and button in words
python3 "$KIT/scripts/ai_client.py" shot shop.jpg                # then look at the picture
python3 "$KIT/scripts/ai_client.py" click "Emerald"
python3 "$KIT/scripts/ai_client.py" log                          # pack errors since the last call
python3 "$KIT/scripts/ai_client.py" stop
```

Leave the client running between changes. `connect` joins again in seconds, `reload_packs` loads a changed pack and prints
its errors. After 30 minutes without a command it ends by itself (`--idle-exit`).

Measured without a graphics card on ten shared processor cores: `state` 0.1 s, `click` 0.7 s, `shot` 0.3 to 1 s, joining again
2 to 6 s, a film of 72 pictures 5 to 10 s. Between commands the invisible client draws one picture in two seconds, so it leaves
the processor to the server. The very first start takes longer, because Fabric prepares the game once. On a crowded computer
without a graphics card a start may take two minutes: the shader for the texts of a pack is compiled before the first picture.
"The client is ready" comes only after that.

## Commands

| Command | What it does |
|---|---|
| `state` | place, health, item in hand, sidebar, boss bars, title, action bar, tab list, target, in water, operator level, messages since the last call; `--bag` also what he carries |
| `screen` | open screen: slots with name, lore, model; buttons, fields, checkboxes with text, place, on or off |
| `texts` | every text in the picture with its place, also HUD and custom fonts |
| `words` | every word one by one, also inside a drawn menu, and which words belong to one click ("card") |
| `pointer` | the thing under the mouse after `hover`: name, tooltip, price; and the bag |
| `around` | what he can see from here with side and steps, how far the way is free on eight sides, holes, water |
| `at_picture X Y` | what stood at this point of the last picture, how far it is, and whether one can walk there |
| `watch 60` | what happens to him, line by line, see below |
| `entities [name]` | holograms, NPCs, displays near the player, with text, item and model, also behind walls |
| `look_at`, `walk_to`, `use`, `attack` | target is `x y z`, or a name or type; `--seconds 3` holds the button |
| `walk_to --careful --sees` | walks like a person: stops when something happens, and runs into walls nobody can see |
| `halt` | ends a walk, a held button or a waiting of another shell at once (`stop` ends the client) |
| `click TEXT` | a button, an item by name or lore, or a link in a text. Also `--slot 11`, `--at X Y`, `--right`, `--shift`, `--nth 2` |
| `hover`, `scroll`, `type TEXT --field LABEL`, `key esc`, `close` | the rest of mouse and keyboard |
| `command /x`, `chat hello`, `select 3` | as the player |
| `wait_for` | `screen`, `text`, `gone`, `chat`, `title`, `actionbar`, `item`, `entity`, `seen NAME` (in sight), `event KIND`, `sound "bell"`, `near "x y z r"`, `ticks 20`, `no_screen`, `world`, `packs`; several together; `--timeout 10` |
| `shot FILE` | `--no-hud`, `--no-screen`, `--size 1920x1080`, `--gui-scale 2`, `--person third`, `--fov 30`, `--camera "x y z yaw pitch"`, `--crop "x y w h"`, `--zoom 3` |
| `film FILE SECONDS` | exact step per picture; `--fps 20`, `--path "x y z yaw pitch; ..."`, `--do "command /boss"`; also makes a contact sheet |
| `log`, `packs --use NAME.zip`, `reload_packs` | errors with the file that caused them, choose and reload packs |
| `perf 5` | milliseconds per picture, entities, chunks, particles |

Texts are compared without colours, icon characters, capitals and small capitals: `click shop` finds `ꜱʜᴏᴘ`.
`--json` gives the whole answer. `COMMAND --help` lists all options. The exit code is 0 only when it worked, and a refusal
says what is on the screen instead.

## What the player notices

`entities` knows everything the server sent, also behind walls. A player does not. These commands answer from his eyes:

```text
> around
At 0.5 61 40.5. In sight:
  ahead, 6 steps: mannequin #31 "Lan"
  right, 9 steps, 3 above: text display #12 says "Market"  (not in the picture)
4 more near by, but hidden
Free steps: ahead 5 (wall), ahead right 30+, right 11 (water), ... left 3 (hole)
Hole: left, 4 steps, 7 deep
```

- Sides are the eight words `ahead`, `ahead right`, `right` ... from where he looks. A step is a block, rounded.
- `seen` in the JSON says how much of a thing no block hides (0.1 to 1). Glass, leaves and water let the look pass.
- `way_ends` says why the way ends: wall, too high, door, gate, water, lava, fire, hole, `something invisible` (a barrier).
- `around --all` adds what is hidden. That is for you, not for a judgement about how clear a place is.

`watch` tells what happens in the moment it happens. Run it in a second shell, or ask afterwards with `watch 0 --since N`
(it remembers the last 1000 lines; N is in the last line of the answer before):

| Kind | Tells |
|---|---|
| `hurt`, `healthy`, `hungry`, `fell`, `death`, `respawn` | hearts, cause, who did it and from which side; `THERE IS NO GROUND BELOW` after a respawn |
| `chat`, `title`, `subtitle`, `actionbar`, `bossbar`, `sidebar` | the words; a running number is told only when its text changes |
| `window_opened`, `window_changed`, `window_closed` | title, what is new in it, and whether the player or the server closed it |
| `jump`, `pulled` | the server moved him, how far, and which window stayed open |
| `got`, `lost`, `effect`, `effect_gone`, `xp` | item with its shown name and count |
| `sound` | the caption with side and steps; `UNKNOWN TO THE PACK` when no pack has this sound |

A walk says how it ended. With `--careful` it stops for hurt, fell, title, a chat line for him, or when the server moves him;
in every case also for a window, a wall or a deep drop:

```text
> walk_to 0.5 61 15.5 --careful --sees
did not arrive: the way is blocked by something invisible. The player is at 0.5 61 37.7
```

`at_picture 610 200` turns "that red roof there" into a place. It remembers the last 40 pictures and from where each was
taken. When you look at a smaller copy, say how big: `--of 768x432`.

Cost, measured on ten shared processor cores: `around` takes 2 to 4 ms of the game thread, 8 ms at worst on a quiet computer and 40 ms
on a crowded one; the answer is there after 35 to 45 ms. While a `watch` listens and nothing happens, the invisible client needs about
a third of one core. Most events arrive 25 to 100 ms after the command on the server, sometimes 250.

### From Python

```python
import sys; sys.path.insert(0, "/path/to/minecraftkit/scripts")
from ai_client import Link, run_folder, around, watch, walk, halt, at_picture, words, pointer

with Link(run_folder("default") / "mckit-eyes.json") as link:
    print(around(link)["way"])
    end = walk(link, "Lan")                 # {"stopped_by": "arrived" | "hurt" | "blocked" | ..., "by": {...}, "walked": 8.2}
    link.call("click", {"text": "Shop"})    # every command of the table works like this
    news = watch(link, print, seconds=5, until=["window_opened"])      # news["last"] is the number for the next since=
```

One `Link` does one thing at a time. A program that walks and listens opens two.

## A test in one file

```text
name: Shop look
server: localhost

expect seen "Merchant"
command /shop
wait_for screen "Shop"
expect text "Emerald"
expect no text "null"
shot shop
click "Emerald"
expect chat "bought"
expect event got
expect value scoreboard.lines.0 contains 90
film boss.mp4 4 --do "command /boss spawn"
expect no problems
```

`python3 "$KIT/scripts/ai_client.py" play shop.txt` starts a client when none runs, joins, does the steps, and writes
`eyes-report/shop-look/`: `report.txt`, `report.json`, all pictures and `sheet.jpg`. Exit code 1 means a step failed.

| Line | Meaning |
|---|---|
| any command from above | done; when it cannot be done, the test stops there and takes a picture |
| `expect` + the words of `wait_for` | must become true within 3 s (`--timeout`); a failure is noted and the test goes on |
| `expect no text X`, `expect no screen X`, `expect no seen X`, `expect no event death`, `expect no sound X` | must not be there, or must not have happened since the last action |
| `expect value PATH = X` | a value of `state --json`; also `contains`, `>=`, `<=` |
| `expect no problems [texture]` | nothing new in the client log; kinds: shader, font, texture, model, sound, pack |
| `console COMMAND` | console of a local test server: `play FILE --project FOLDER` for `mckit.py try`, or `MCKIT_EYES_RCON=port:password` |
| `pause 1.5` | only when there is nothing to wait for |

The same as JSON: `{"name": "...", "server": "...", "steps": ["command /shop", ["click", "Emerald"]]}`.

## With a MCKit project

```text
python3 "$KIT/scripts/mckit.py" try --accept-eula --offline --player MCKitEyes      # leave it running
python3 "$KIT/scripts/ai_client.py" play shop.txt --server localhost --project .
```

`--offline` lets the client join without a login. The test server listens on this computer only. `--player` gives it operator
rights, so `/tick`, `/tp` and `/give` work in the test.

## Films

Every picture shows the game exactly 20 / fps ticks after the one before, also when the computer needs 200 ms per picture.
The client asks the server for slower ticks (`/tick rate`) while it records and sets them back afterwards. Without the right
to use `/tick` the film still works, but movements of the server look too fast; the answer then says so. You cannot watch a
film, so read the contact sheet `NAME-sheet.jpg`: nine pictures with their time.

## Accounts and servers

- Without an account the client joins only this computer and the local network. It refuses other addresses on purpose.
- For an online server: put the jar of that version from `site/downloads/` (`mckit-eyes-1.1.0.jar` is for 1.21.11) and Fabric Loader into an instance of the user's own launcher,
  let the user log in there, then `ai_client.py --game-dir INSTANCE/.minecraft state`. MCKit never sees the login.
- Only on servers the user owns or may test. A client that clicks by itself breaks the rules of most public servers.
- The control port listens on 127.0.0.1, takes a random token per start from `mckit-eyes.json` in the game folder, and has no way to run programs.

## Pitfalls

- **A click does nothing.** `screen` shows `SWITCHED OFF`, or the server closed the menu. `wait_for` before you click.
- **A dialog button opens "Confirm Command Execution".** The game asks when `run_command` needs operator rights or writes chat in
  the player's name (`/say`, `/me`, `/msg`). Players see the same: use `/trigger` or a custom action of the plugin.
- **Purple and black item.** `screen` says `MODEL MISSING IN THE PACK`; the game writes no log line when only the id in `item_model` is wrong.
- **Free camera shows holes.** Only chunks around the player are loaded. Move the player near first (`/tp`, spectator mode).
- **`--gui-scale` is smaller than asked.** The interface needs 320 x 240 pixels per step: 1280x720 allows 3, 1920x1080 allows 4.
- **The pack has a broken shader.** The game then drops all server packs and answers `failed_reload`; read `log`.
- **`perf` without a graphics card** measures the processor. Compare two states on the same computer, never with a player's fps.
- **"The captions of sounds are missing".** The game was prepared by an older MCKit. `prepare --yes` once more gets one small file.
- **A thing stands there, but `around` does not name it.** It is hidden, invisible (an interaction box), or farther than 32 blocks (`--radius 64`).
- **`hidden` is high in the open.** Displays that are shrunk to nothing count as hidden too: animations keep them ready.
- **Messages are gone.** `state` shows only new ones; `state --last 20` shows them again.
- **Memory.** `start` refuses when too little is free. The number of `--memory` (1200) is for the whole program, not the
  Java heap; big packs need more.

## What else exists

| Project (licence) | Good for | Why it is not used here |
|---|---|---|
| HeadlessMC with HMC-Specifics (MIT) | runs every version from the command line, lists and clicks buttons, takes a screenshot | no structured state, camera, film, waiting or pack errors; the nearest relative, use it for versions this client does not have |
| Fabric client gametest API (Apache-2.0) | tests of a mod inside its own build | tests are compiled Java, not commands to a running client |
| Baritone (LGPL-3.0) | long walks, mining | much more than a menu test needs; other Fabric mods can be added with `start --mod FILE` |
| mineflayer and prismarine-viewer (MIT), Azalea (MIT), Minecraft Console Client | bots without the game | do not draw resource packs, shaders and dialogs as the game does |
| Prism Launcher (GPL-3.0) | playing with the user's own account | needs a window and a person; goes well with `--game-dir` |

Source of the mod and how it is built and moved to the next version: `client-mod/README.md`.

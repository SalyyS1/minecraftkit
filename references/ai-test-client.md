# AI Test Client

A real Minecraft 1.21.11 client that you, the assistant, look through and use: `scripts/ai_client.py`. It draws what a
player sees (packs, shaders, dialogs, models, fonts) and answers in plain text and small pictures. It works without a
screen on a Linux server and in a normal window on Windows, macOS and Linux desktops.

## Which test client

| You want to know | Use |
|---|---|
| Do commands, permissions, economy, ten players at once work | the protocol bot, [autonomous-bot-qa](autonomous-bot-qa.md): about 160 MB per bot, sees no pictures |
| How does it look, is the text readable, does the click work, does the pack load without errors | this client: about 1.2 GB, one player |
| A quick look at a pack or map without a game | the preview scripts (`map_shots.py`, `dialog_render.py`, `model_shots.py`) |

## Once: get the game

```text
python3 scripts/ai_client.py prepare          says what is missing and how big it is
python3 scripts/ai_client.py prepare --yes    downloads it
```

Everything comes from the servers of Mojang and Fabric to the user's own computer, each file checked against its hash.
MCKit ships only its own small mod. **Ask the user before `--yes`**: using the game means accepting the Minecraft EULA.
About 115 MB; music, sounds and most languages are left out (`--sounds`, `--lang de_de` add them). Files of another launcher
on this computer are reused. Java 21 is used when it is installed, otherwise it comes from Mojang too (110 MB).
Linux without a screen needs `apt install xvfb libgl1-mesa-dri libglx-mesa0`. Linux on ARM is not possible: Mojang has no client for it.

## The loop

```text
python3 scripts/ai_client.py start --server localhost     10 to 60 seconds; accepts the server's resource pack
python3 scripts/ai_client.py command /shop
python3 scripts/ai_client.py wait_for screen "Shop"
python3 scripts/ai_client.py screen                       every item and button in words
python3 scripts/ai_client.py shot shop.jpg                then look at the picture
python3 scripts/ai_client.py click "Emerald"
python3 scripts/ai_client.py log                          pack errors since the last call
python3 scripts/ai_client.py stop
```

Leave the client running between changes. `connect` joins again in seconds, `reload_packs` loads a changed pack and prints
its errors. After 30 minutes without a command it ends by itself (`--idle-exit`).

Measured without a graphics card on ten shared processor cores: `state` 0.1 s, `click` 0.7 s, `shot` 0.3 to 1 s, joining again
2 to 6 s, a film of 72 pictures 5 to 10 s. Between commands the invisible client draws one picture in two seconds, so it leaves
the processor to the server. The very first start takes longer, because Fabric prepares the game once.

## Commands

| Command | What it does |
|---|---|
| `state` | place, health, item in hand, sidebar, boss bars, title, action bar, tab list, target, messages since the last call |
| `screen` | open screen: slots with name, lore, model; buttons, fields, checkboxes with text, place, on or off |
| `texts` | every text in the picture with its place, also HUD and custom fonts |
| `entities [name]` | holograms, NPCs, displays near the player, with text, item and model |
| `look_at`, `walk_to`, `use`, `attack` | target is `x y z`, or a name or type; `--seconds 3` holds the button |
| `click TEXT` | a button, an item by name or lore, or a link in a text. Also `--slot 11`, `--at X Y`, `--right`, `--shift`, `--nth 2` |
| `hover`, `scroll`, `type TEXT --field LABEL`, `key esc`, `close` | the rest of mouse and keyboard |
| `command /x`, `chat hello`, `select 3` | as the player |
| `wait_for` | `screen`, `text`, `gone`, `chat`, `title`, `actionbar`, `item`, `entity`, `near "x y z r"`, `ticks 20`, `no_screen`, `world`, `packs`; several together; `--timeout 10` |
| `shot FILE` | `--no-hud`, `--no-screen`, `--size 1920x1080`, `--gui-scale 2`, `--person third`, `--fov 30`, `--camera "x y z yaw pitch"`, `--crop "x y w h"`, `--zoom 3` |
| `film FILE SECONDS` | exact step per picture; `--fps 20`, `--path "x y z yaw pitch; ..."`, `--do "command /boss"`; also makes a contact sheet |
| `log`, `packs --use NAME.zip`, `reload_packs` | errors with the file that caused them, choose and reload packs |
| `perf 5` | milliseconds per picture, entities, chunks, particles |

Texts are compared without colours, icon characters, capitals and small capitals: `click shop` finds `ꜱʜᴏᴘ`.
`--json` gives the whole answer. `COMMAND --help` lists all options. The exit code is 0 only when it worked, and a refusal
says what is on the screen instead.

## A test in one file

```text
name: Shop look
server: localhost

command /shop
wait_for screen "Shop"
expect text "Emerald"
expect no text "null"
shot shop
click "Emerald"
expect chat "bought"
expect value scoreboard.lines.0 contains 90
film boss.mp4 4 --do "command /boss spawn"
expect no problems
```

`python3 scripts/ai_client.py play shop.txt` starts a client when none runs, joins, does the steps, and writes
`eyes-report/shop-look/`: `report.txt`, `report.json`, all pictures and `sheet.jpg`. Exit code 1 means a step failed.

| Line | Meaning |
|---|---|
| any command from above | done; when it cannot be done, the test stops there and takes a picture |
| `expect` + the words of `wait_for` | must become true within 3 s (`--timeout`); a failure is noted and the test goes on |
| `expect no text X`, `expect no screen X` | must not be there |
| `expect value PATH = X` | a value of `state --json`; also `contains`, `>=`, `<=` |
| `expect no problems [texture]` | nothing new in the client log; kinds: shader, font, texture, model, sound, pack |
| `console COMMAND` | console of a local test server: `play FILE --project FOLDER` for `mckit.py try`, or `MCKIT_EYES_RCON=port:password` |
| `pause 1.5` | only when there is nothing to wait for |

The same as JSON: `{"name": "...", "server": "...", "steps": ["command /shop", ["click", "Emerald"]]}`.

## With a MCKit project

```text
python3 scripts/mckit.py try --accept-eula --offline --player MCKitEyes      leave it running
python3 scripts/ai_client.py play look.txt --server localhost --project .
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
- For an online server: put `site/downloads/mckit-eyes-1.0.0.jar` and Fabric Loader into an instance of the user's own launcher,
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
- **Messages are gone.** `state` shows only new ones; `state --last 20` shows them again.
- **Memory.** `start` refuses when too little is free. The number of `--memory` (1200) is for the whole program, not the
  Java heap; big packs need more.

## What else exists

| Project (licence) | Good for | Why it is not used here |
|---|---|---|
| HeadlessMC with HMC-Specifics (MIT) | runs every version from the command line, lists and clicks buttons, takes a screenshot | no structured state, camera, film, waiting or pack errors; the nearest relative, use it for versions other than 1.21.11 |
| Fabric client gametest API (Apache-2.0) | tests of a mod inside its own build | tests are compiled Java, not commands to a running client |
| Baritone (LGPL-3.0) | long walks, mining | much more than a menu test needs; other Fabric mods can be added with `start --mod FILE` |
| mineflayer and prismarine-viewer (MIT), Azalea (MIT), Minecraft Console Client | bots without the game | do not draw resource packs, shaders and dialogs as the game does |
| Prism Launcher (GPL-3.0) | playing with the user's own account | needs a window and a person; goes well with `--game-dir` |

Source of the mod: `client-mod/`. Build: `./gradlew remapJar`, result in `client-mod/out/libs/`.

# Season Parade

Twenty players without a window join a Minecraft 1.21.11 server, walk to the plaza of the winter spawn, greet each other, form a circle, a heart, a snowflake and the number 4, and play a small petal hunt. A report says what worked, bot by bot.

It is a show, and it is a real test: the bots walk with the game's physics, read chat, pick up items, use `/trigger` and open a barrel, and the server itself confirms the result.

## Quick start

You need Node 22 or newer and a **test server you run yourself**, with `online-mode=false`, on the same computer. Never do this on a server that other people can reach: without online mode anyone can join under any name.

1. Unzip the folder and open a terminal in it.
2. `npm install`
3. `npm run quick -- --port 25565`

Four bots join, say hello and wave. Open `quick-report.html`.

## The full parade

1. Install the winter island from the `four-seasons-spawns.zip` download on the same site and follow its README.
2. In `server.properties` set `enable-rcon=true`, `rcon.port=25575`, a password in `rcon.password`, and `max-players` to 30. Restart.
3. Tell the runner the password. It is read from the environment, so other users cannot see it in the process list:
   - Linux and macOS: `export MC_RCON_PASSWORD=yourpassword`
   - Windows PowerShell: `$env:MC_RCON_PASSWORD="yourpassword"`
4. `npm run check` draws the formations as text and finds mistakes without a server.
5. `npm run parade`. Join with your own client to watch; `/tp 0 66 26` and look north.

## Commands

`node scenario-runner.mjs FILE.json` with these options:

| Option | Meaning |
|---|---|
| `--check` | validate the file and draw the shapes, no connection |
| `--host`, `--port`, `--version` | replace the values in the file |
| `--bots N` | change the number of bots |
| `--var key=value` | change a value used as `{key}` in the steps |
| `--report out.json`, `--html out.html` | where to write the reports |
| `--allow-remote` | needed for any host but this computer |

The exit code is 0 when everything passed, 1 when a step failed, and 2 when the run could not start.

## Scenario file

```json
{
  "name": "Two friends",
  "cast": { "names": ["Mira", "Koa"] },
  "steps": [
    { "name": "Meet", "do": "form", "shape": "line", "center": [0, 5], "size": 3, "face": "south" },
    { "name": "Greet", "do": "chat", "say": "Hi, I am {name}" },
    { "name": "Koa heard it", "do": "expect", "who": "Koa", "what": "chat", "pattern": "I am Mira" }
  ]
}
```

`setup` runs before the bots join, `steps` after, and `teardown` always, also after a failure. Every step can have `name`, `who` and `hold_ms` (wait afterwards). `who` is `"all"`, a number, a name, `{"from": 1, "to": 5}` or a list of those.

| `do` | Fields | What happens |
|---|---|---|
| `walk` | `to`, `via`, `spread` | the group walks to a place |
| `form` | `shape`, `center`, `size`, `rotate`, `digit`, `rows`, `face`, `around` | line, rows, circle, heart, snowflake, or digit 1 to 4. `around` is `[x, z, radius]` of an obstacle the bots walk around |
| `goto_each` | `points` | bot 1 to the first point, bot 2 to the second |
| `chat` | `say`, `gap_ms` | one after another |
| `command` | `run` | each bot types a command |
| `emote` | `kind`, `times` | wave, bow, jump, ripple |
| `look` | `at` | look at a block |
| `open` | `block`, `take` | open a container, take an item |
| `rejoin` | `cycles` | leave and come back |
| `console` | `run`, `each`, `expect` | server commands over RCON; the reply must match `expect` |
| `expect` | `what` | online, chat, no_chat, inventory, position, health; waits up to `within_ms` |
| `wait` | `ms` | |

`{name}`, `{i}`, `{x}`, `{y}`, `{z}`, `{count}` and everything in `vars` are filled in. Coordinates are the centre of the player, so use `0.5` for the middle of a block.

## How it works

One Node process holds all connections through [mineflayer](https://github.com/PrismarineJS/mineflayer). A formation is a list of points; each bot gets the nearest free one, steers there in a straight line, jumps over single steps and sneaks the last block so that it stops on the spot. The runner then asks *another* bot where it sees this player. That is the server's opinion, and it goes into the report as a small map.

## When it does not work

| Message | Cause |
|---|---|
| `No server at 127.0.0.1:25565` | the server is not up yet, or uses another port |
| `online-mode=false` in the hint | the server wants real accounts |
| `Connection throttled` | bots from another machine join too fast: `connection-throttle: -1` in `bukkit.yml` of the test server |
| `stopped 3.3 blocks short` | something is in the way; the bots do not search a path. Add way points with `via`, or `around` for a tree or fountain |
| `The installed mineflayer does not know Minecraft ...` | update mineflayer, or choose a version it knows |

## What was tested

- All 37 steps passed with 20 bots on Paper 1.21.11 build 133, mineflayer 4.39.0 and Node 22, filmed by a real 1.21.11 client.
- In every formation, another player saw each bot at most 0.42 blocks from its place.
- All 20 bots together used 264 MB in one process.
- The server confirmed 20 collected petals, 20 trigger answers and one cookie from a barrel.
- Wrong files, a closed port, a wrong RCON password and a remote address each stop with one clear sentence.

## Limits

- No path finding, no fighting, no building. Bots walk straight lines on ground a player can walk.
- Bots have default skins and no window. Pictures and films come from a real client that watches.
- Signed chat, online mode and proxies are not supported.

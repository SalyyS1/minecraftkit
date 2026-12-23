# Headless Bots For Minecraft Tests

How to let scripted players test a Minecraft Java server. The facts were checked on Paper 1.21.11 (build 133) with mineflayer 4.39.0 and Node 22. The complete example is `showcase/bot/` in the kit's repository.

## 1. Choose the right tool

| Question | Use | Why |
|---|---|---|
| Is the server up, which version, how many players? | Server list ping (`mc_bot_ping_server`) | No login, works on any server you may ask |
| I need somebody to hit, kill, reward or film: kill effect, crate, cutscene | `scripts/test_player.py`, section 4 | Plain Python, nothing to install, stays until you stop it |
| Does a feature work for a player: command, menu, item, message? | One bot with checks | Fast, exact, repeatable |
| Do several players work together, does joining and leaving leak? | `scenario-runner.mjs` with 5 to 20 bots | All bots in one process, one timeline, one report |
| How does the server behave under load? | 20 to 40 bots, plus tick times from the server | Bots only create the load. Measure on the server |
| Does it look right: textures, particles, shaders, menus? | A real client with screenshots | A bot has no renderer |
| Is a plugin fit for release? | `end-to-end-qa-pipeline.md` | Combines jar checks, bots, tick times and the log |

Drawings that some kit tools make of a bot's state are diagrams, not screenshots. Never show them as pictures of the game. A run in `simulate` mode proves nothing about a server.

## 2. Verified facts

| Fact | Value |
|---|---|
| mineflayer 4.39.0 knows | up to 1.21.11 (protocol 774) and 26.1. Not 26.2 or 26.3 |
| Node version | 22 or newer; mineflayer 4.39.0 says so in `engines` |
| Clean install | `npm install --omit=optional`: 89 packages, 28 s, 533 MB on disk. The optional viewer makes it far larger and is not needed |
| Memory | One process per bot (`worker.mjs`, `pool-runner.mjs`): 126 to 154 MB each, plan 160. All bots in one process (`scenario-runner.mjs`): 199 to 264 MB for 20 bots with view distance 2, because game data is loaded once |
| Join time | 0.15 to 0.9 s per bot on a quiet machine, up to 2 s while a client was filming |
| Account | the server needs `online-mode=false` |
| Yaw | mineflayer uses radians, 0 = north, counter-clockwise. F3 shows degrees, 0 = south. `mineflayer = pi - radians(F3)` |

Game rules have new names in 1.21.11: `spawn_mobs`, `advance_time`, `respawn_radius`, `random_tick_speed`. `setworldspawn` accepts any dimension (`execute in seasons:winter run setworldspawn 0 53 38 180 0`), but it only moves the respawn point; see the pitfalls.

## 3. Set up on a clean machine

```sh
cd bot                               # in the repository; or the unzipped season-parade folder
npm install --omit=optional
node scenario-runner.mjs quick-start.json --check
node scenario-runner.mjs quick-start.json --port 25565 --html report.html --report report.json
```

The runner stops with one clear sentence when Node is too old, mineflayer is missing or does not know the version, the port is closed, the RCON password is wrong, or the target is not this machine.

Test server, `server.properties`: `online-mode=false`, `server-ip=127.0.0.1`, `max-players` above the number of bots, `enable-rcon=true` with a password when the scenario has console steps, `pause-when-empty-seconds=-1` when you measure between runs.

## 4. A scenario

```json
{
  "name": "Shop smoke test",
  "server": { "port": 25565, "version": "1.21.11" },
  "cast": { "count": 3, "prefix": "Shopper" },
  "setup": [{ "do": "console", "run": "scoreboard objectives add petals dummy" }],
  "steps": [
    { "name": "Money", "do": "console", "each": true, "run": "scoreboard players set {name} petals 50" },
    { "name": "Open the shop", "do": "command", "run": "shop buy flower" },
    { "name": "Got the flower", "do": "expect", "what": "inventory", "item": "poppy", "min": 1 },
    { "name": "Paid for it", "do": "console", "each": true, "run": "scoreboard players get {name} petals", "expect": "has 40 " },
    { "name": "Come back", "do": "rejoin" },
    { "name": "Still there", "do": "expect", "what": "inventory", "item": "poppy" }
  ],
  "teardown": [{ "do": "console", "run": "scoreboard objectives remove petals" }]
}
```

Run it with `MC_RCON_PASSWORD` and `MC_RCON_PORT` in the environment. The steps are `walk`, `form`, `goto_each`, `chat`, `command`, `emote`, `look`, `open`, `rejoin`, `console`, `expect` and `wait`; `showcase/bot/README.md` lists their fields. A typing mistake is reported with the step number before anything connects.

For one bot with login prompts, menus and scoreboards use `bot/worker.mjs`, which reads a stage plan from standard input:

```sh
echo '{"port":25565,"version":"1.21.11","username":"Tester","stages":[
 {"action":"join"},{"action":"auth"},{"action":"command","message":"/menu"},
 {"action":"assert_gui","title_pattern":"Menu"},{"action":"click_slot","slot":11}]}' | node bot/worker.mjs
```

It answers `/register` and `/login` prompts in English and Vietnamese and replaces the password in all output.

### A player that only has to be there

```sh
python scripts/test_player.py stay Bob --server localhost:25565 --count 3 --respawn 5 --say "/login test1234" --for 60
```

Bob, Bob2 and Bob3 join, say yes to the resource pack, accept teleports and come back 5 s after a death. Without `--for` they stay until Ctrl+C. Each event is a line: `joined at`, `at` (moved by the server), `health`, `chat`, `action bar`, `died`, `respawned`, `gone`. Exit code 0 means that all joined and stayed.

- Paper 1.21.11, offline mode, this computer or the local network only. Other addresses are refused.
- It stands still. It does not fall and hits do not push it. Left in the air it is kicked for flying after 4 s unless `allow-flight=true`.
- It does not download the pack, open menus or click. Use the bots above for that, and a real client for the look.
- Chat from the server keeps its translation keys: `death.attack.player Bob Alex` means "Bob was slain by Alex".
- Monsters kill it at night. For a quiet test: `/difficulty peaceful`.

## 5. Writing checks that mean something

1. **Ask the server, not the bot.** The bot's own position is a guess until the server accepts it. The runner reads each position through another bot. For items and scores use an RCON reply such as `clear NAME item` -> `Removed 1 item`.
2. **Wait for a condition, not for a time.** `expect` retries until `within_ms` is over. Fixed waits are too short on a slow machine and waste time on a fast one.
3. **Check that the opposite fails.** Give one bot no money and expect the shop to refuse.
4. **Look for silence.** `no_chat` with a pattern such as `internal error` catches commands that broke politely.
5. **Clean up in `teardown`.** It also runs after a failure.

## 6. Pitfalls that really happened

- **Bots stuck at the first step up.** At a wall mineflayer stops exactly on the block border. Paper counts that as inside the block, moves the bot back and clears "on ground", so it can never jump. All 20 bots stopped at the same line. `bot.physics.playerHalfWidth = 0.3001` after the spawn fixes it; both runners set it.
- **Movement that never left the bot.** `bot/worker.mjs` drops position packets of idle bots to save traffic. The filter also swallowed its own `move` stage, which still said "passed". It now opens during a move and compares the distance walked.
- **Made-up telemetry.** The worker reported `tps: 20.0` whatever the server did. It now computes TPS from the world age the server sends each second, and reports null until it has 5 s of data. Sidebar lines and `/title ... actionbar` text came back empty on 1.21.11 because mineflayer misses those packets; the worker reads them itself.
- **"Passed" for an unknown action.** A misspelt action counted as done. It is now a failure. Check your own tools for the same mistake.
- **RCON connection closed.** Minecraft closes RCON when two packets arrive in one read. Send the next command only after the reply. Replies are split at 4096 bytes.
- **A refused command looks like a normal reply.** RCON has no error flag. `That position is not loaded` after a `setblock` is only text. Use `forceload add` first and match the reply.
- **New players do not always arrive at the new spawn.** `setworldspawn` in another dimension moved the respawn point, but Paper still put new players into the default world first. Teleport each bot in the first step.
- **A tree in the way.** The runner walks straight lines. Six of 20 bots got stuck behind the trunk in the middle of a circle. `"around": [x, z, radius]` sends them along the edge, `via` adds way points.
- **Keepalive timeouts on a machine that is out of memory.** The server froze for more than 10 s while the system was swapping, and 8 bots were dropped. That is a finding about the machine, not about the plugin. Look at free memory before you blame the code.
- **`Connection throttled`.** Bukkit allows one join per address every 4 s (`connection-throttle: 4000`). `127.0.0.1` is exempt, so the problem appears only when bots run on another machine or container. Set it to `-1` on the test server.
- **Chat too fast.** The server kicks for spam. Leave about 300 ms between lines of different bots and more for the same bot.
- **Shapes with players on top of each other.** Players are 0.6 blocks wide. Below 0.8 blocks between two places a shape is hard to read. A heart needs an even number of bots, or the notch at the top closes.
- **Players push each other.** Put the bots in a team with `collisionRule never`.
- **Ice.** Bots slide past the target. Sneaking for the last block stops them in place.
- **`hideErrors: true` in mineflayer hides real errors.** Listen to `error`, `kicked` and `end`, and treat a lost connection as a failure.
- **Stopping the test process does not stop a recorder.** If a script starts ffmpeg next to the bots, end it in a `finally` block.

## 7. Load tests

Bots with a small view distance ask for few chunks, so they are cheaper for the server than real players. Say this next to every number. Raise the number in steps (5, 10, 20), hold each for two minutes, and read `/mspt` or spark on the server. Keep the bots on the same machine only for functional tests; for load they compete with the server for CPU.

## 8. Test recipe

1. `--check`, then one bot, then all.
2. Run twice in a row. The second run finds data that the first left behind.
3. Break one thing on purpose and see the run fail with a useful message.
4. Read the server log for errors in the same period.
5. Keep the JSON report with the plugin version and the Paper build.

Unit tests without a server: `node --test bot/test/scenario.test.mjs`.

## 9. Minecraft 26.x

26.1 is in mineflayer's tested list but was not run here. For 26.2 and 26.3 use ViaVersion with ViaBackwards on the test server and a 1.21.11 bot, or the kit's plain protocol probes. A bot that joins through a translation does not test new 26.x content.

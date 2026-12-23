---
name: mc-bot
description: "Test players for Minecraft: cho 30 bot vào thử, test tải, vào game chụp hình. Bots that join, walk, chat, click and trade on your own server, load tests, reports, and a real client for screenshots. Fake players on a public server: it says why not. Discord bots: mc-build."
---

# Headless Minecraft Bots

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.

Bots prove what the server does with real connections. They do not see graphics. For looks, clicks and pictures use the real client of
`KIT/references/ai-test-client.md` (`scripts/ai_client.py`). For one more player who joins, stays, dies and respawns without an installation:
`python KIT/scripts/test_player.py stay NAME --server localhost --respawn 6`.

## Workflow

1. Load `KIT/references/autonomous-bot-qa.md`. It has the decision table, the scenario format, the numbers and the pitfalls.
2. Confirm the target: a server the user runs, `online-mode=false`, the exact version. Refuse to send bots to anyone else's server.
3. Find the runner: `bot/scenario-runner.mjs` in the repository, or the `season-parade.zip` download. The installed skill folder does not contain it. Install with `npm install --omit=optional` on Node 22 or newer.
4. Write the scenario as JSON and run it with `--check` first.
5. Give every action a check that the server confirms: a chat line another bot saw, an item in the inventory, an RCON reply. "The command was sent" is not a result.
6. Report the numbers and the failed steps from the JSON report. Remove test data in `teardown`.

## Safety

Keep passwords in environment variables, never in the scenario or the command line. Bots are load: start with a few, and stay on this machine unless the user owns the target. Never use bots to fake player numbers, to spam, or to get around bans and logins.

---
name: mc-bot
description: "Run headless Minecraft Java players against a test server: scripted scenarios for one or many bots (join, login prompts, walk, formations, chat, commands, menus, containers, rejoin), assertions on chat, inventory, position and server replies, join and load tests, and JSON or HTML reports. Use whenever automated players, bot tests, gameplay checks without a client, or load tests with many players are requested."
---

# Headless Minecraft Bots

Bots prove what the server does with real connections. They do not see graphics; use a real client for looks.

## Workflow

1. Locate the shared `minecraftkit` root: sibling `../minecraftkit` after install, or `../..` from source.
2. Load `<minecraftkit-root>/references/autonomous-bot-qa.md`. It has the decision table, the scenario format, the numbers and the pitfalls.
3. Confirm the target: a server the user runs, `online-mode=false`, the exact version. Refuse to send bots to anyone else's server.
4. Find the runner: `bot/scenario-runner.mjs` in the repository, or the `season-parade.zip` download. The installed skill folder does not contain it. Install with `npm install --omit=optional` on Node 22 or newer.
5. Write the scenario as JSON and run it with `--check` first.
6. Give every action a check that the server confirms: a chat line another bot saw, an item in the inventory, an RCON reply. "The command was sent" is not a result.
7. Report the numbers and the failed steps from the JSON report. Remove test data in `teardown`.

## Safety

Keep passwords in environment variables, never in the scenario or the command line. Bots are load: start with a few, and stay on this machine unless the user owns the target. Never use bots to fake player numbers, to spam, or to get around bans and logins.

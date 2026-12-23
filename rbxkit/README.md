# RBXKit

[Tiếng Việt](README.vi.md)

<!-- PICTURE 1 (wide, about 1600 x 900): one finished game of the kit, taken in the game. No logo, no classic avatar. -->

RBXKit lets an AI assistant build a Roblox game together with you. You talk in your own words; the assistant makes the world, the code, the screens and the sounds. It lets test players play the game and shows you pictures before it says that something is done.

## Start

You need [Node](https://nodejs.org) (take the version marked LTS) and one AI assistant, see below.

**Windows:** press the Windows key, type `cmd`, press Enter. Then type this line and press Enter:

```bash
npx -y https://salyys1.github.io/minecraftkit/roblox/rbxkit-1.0.0.tgz
```

(In the blue PowerShell window the same line often ends in red text about scripts. The black window `cmd` does not have this problem.)

**macOS and Linux:** open the program Terminal and type the same line, without `sudo`.

It finds your assistant, says in plain words which folders it will write to, and asks once. Then open your assistant and say, for example:

```text
Use RBXKit and make me a cozy fishing game for Roblox. Show me pictures first.
```

From here on you only talk: "show me", "make it darker", "go back", "add a shop", "let me try it". The assistant runs every command itself.

## What you get

- **A game on the first day.** You do not begin with an empty plate. The first version can be played at once and is then changed step by step: theme, map, rules.
- **Six looks**, each for world and screens together: a loud toy world, a warm island, a fantasy village, dark woods with lamps, a neon city after rain, a clean space station.
- **Ready parts that work together:** saving, rounds, shop, trading, daily rewards, quests, sounds, effects, menus that fit on a phone.
- **A check before every "done".** Wrong names, unsafe messages between player and server, texts that do not fit, places nobody can reach.
- **Test players.** Newcomers with a clock, a cheater, thirty at once. You read what they did, in sentences.
- **All files belong to you.** The game lies in its own folder on your computer and works on without the kit.

<!-- STARTER GAMES: a table with picture, name, one sentence and the sentence to say. Comes with the next version. -->

<!-- PICTURE 2: the same corner of a map in all six looks, in one row. -->

## What you need

| | Without Roblox Studio | With Roblox Studio |
|---|---|---|
| Computer | Windows, macOS or Linux | Windows 10 or newer, macOS 10.14 or newer ([page](https://create.roblox.com/docs/studio/setup)) |
| Roblox account | not needed to begin | needed, free |
| You can | plan, make, check, play with test players, see pictures | all of that, and walk through the real game yourself |
| You cannot | feel the game, publish it | |

When the first game is made, your computer gets four small free programs (about 20 MB) into the folder `.rbxkit`. The test players need one more, r-engine, made by others; the assistant asks you first. Everything comes from its own official page, and the checksums are compared. Nothing is installed into the system.

## What it costs

RBXKit costs nothing. The assistant may cost something; this decides how much you can do in a day. Seen on 23 December 2026:

| Assistant | Free | Paid |
|---|---|---|
| [Claude Code](https://claude.com/pricing) | no | from 20 dollars a month (17 when paid by the year) |
| [Codex](https://learn.chatgpt.com/docs/pricing) | yes, for small tasks | from 8 dollars a month |
| [Antigravity](https://antigravity.google/pricing) | yes, with a weekly limit | more use |

Cursor, GitHub Copilot, Windsurf, OpenCode, Gemini CLI, Kiro and others that read skills work too. A whole game is long work: with a free plan it takes many days. Roblox Studio and a Roblox account are free. For publishing, Roblox has its own conditions.

## What it does not do

- It does not publish anything without your clear yes, and it never asks for your password or a login cookie.
- It does not spend Robux and does not buy players, likes or visits.
- It does not copy other people's games, names, music or models.
- It does not promise success. Whether people like a game shows only when people play it.

## Honest limits

- Version 1 is new. No game made with it has been released to the public yet.
- Without Studio you see drawn pictures, not the real light of Roblox. How it feels, how fast it runs on a phone, sound, and buying with real Robux can only be tried in Roblox itself. The assistant says each time what was not tested.
- Test players find what is broken or unclear. They do not know what is fun. For that you need friends.
- [Roblox decides](https://create.roblox.com/docs/en-us/production/publishing/publish-games-and-places) who may open a game to whom: with an age check, and for players under 16 with more than that. The assistant tells you the rules of the day, but the clicks and answers there are yours.
- The assistant makes mistakes, as people do. Look at the game yourself before you show it to others.

## Later

The newest version: type the line from the [page of the kit](https://salyys1.github.io/minecraftkit/roblox/install/) again. With a word behind it the same line shows where the kit is installed and what you changed (`list`), or takes it away (`uninstall`: only its own files, your games stay):

```bash
npx -y https://salyys1.github.io/minecraftkit/roblox/rbxkit-1.0.0.tgz list
npx -y https://salyys1.github.io/minecraftkit/roblox/rbxkit-1.0.0.tgz uninstall
```

What you changed in the files of the kit is kept. The kit does not collect or send any data about you.

For assistants that cannot run commands, such as Claude Desktop, there is a server for the Model Context Protocol. It works only inside of the folder you name:

```json
{ "mcpServers": { "rbxkit": { "command": "npx", "args": ["-y", "https://salyys1.github.io/minecraftkit/roblox/rbxkit-1.0.0.tgz", "mcp", "--folder", "C:\\Users\\An\\Documents\\Games"] } } }
```

## Licence

Free to use, change and share, also in games that earn money, with the credit "RBXKit by SalyVn / Salyyy".
Selling the files, changed or not, alone or inside of something paid, is not allowed.

Legal text: [LICENSE](LICENSE) for code, [LICENSE-ASSETS](LICENSE-ASSETS) for worlds, art and texts, [CREDITS.md](CREDITS.md) for the work of others, [NOTICE.md](NOTICE.md).

RBXKit is independent, not affiliated with Roblox Corporation. Luau is a trademark of Roblox Corporation.

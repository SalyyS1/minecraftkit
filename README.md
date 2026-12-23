# MCKit, a build kit for Minecraft

[Tiếng Việt](README.vi.md) · [Website](https://salyys1.github.io/minecraftkit/) · [Showcase](https://salyys1.github.io/minecraftkit/showcase.html) · [npm](https://www.npmjs.com/package/minecraftkit) · [Releases](https://github.com/SalyyS1/minecraftkit/releases)

[![CI](https://github.com/SalyyS1/minecraftkit/actions/workflows/ci.yml/badge.svg)](https://github.com/SalyyS1/minecraftkit/actions/workflows/ci.yml)
[![npm](https://img.shields.io/npm/v/minecraftkit)](https://www.npmjs.com/package/minecraftkit)

Skills and tools that help AI assistants such as Claude Code and Codex build Minecraft maps, plugins, shaders, packs and models that work in the game. By SalyVn / Salyyy. The project was called MinecraftKit before; the repository, the npm package and the install command are still named `minecraftkit`.

Making a Roblox game instead? [RBXKit](rbxkit/README.md) lives in this repository too, with [its own website](https://salyys1.github.io/minecraftkit/roblox/) and [its own installation](https://salyys1.github.io/minecraftkit/roblox/install/).

[![Four floating spawn islands filmed in Minecraft](site/media/map/spring-island.webp)](https://salyys1.github.io/minecraftkit/map.html)

## Start

```bash
npx minecraftkit
```

One line, once. On Windows type it in the Command Prompt (press Start, type `cmd`): PowerShell blocks `npx` on a new computer, there `npx.cmd minecraftkit` works. It finds Claude Code or Codex, installs the kit and gets what your computer is missing. Then talk to your assistant:

```text
Use MCKit and make me a jungle temple spawn for my Minecraft server. Show me pictures first.
```

Go on in plain words: "show me", "make it darker", "undo", "add a shop", "let me try it", "put it on my server". You never have to type another command. [How it works](https://salyys1.github.io/minecraftkit/start.html)

![Nine spawn islands, each built from one sentence](site/media/start/themes.webp)

Nine first drafts, each from one sentence: "lantern town", "Viking village with longships", "abandoned hospital". The kit knows 25 settings; for everything else the assistant picks what comes closest and builds the rest.

Want a whole server and do not know where to begin? Say "make a survival server for me and 20 friends". The kit knows 67 kinds of servers and says what it cannot make yet. [Eleven steps from the idea to the open door](https://salyys1.github.io/minecraftkit/server.html)

New projects are made for Minecraft 26.3; 1.21.11 works as well. An old server moves over in steps, with a trial on a copy first.

## Let a stranger play it first

[![The page after three evenings: what is broken, what nobody understood, what was fun](site/media/player/ti.webp)](https://salyys1.github.io/minecraftkit/player.html)

Say "let somebody play my map". A hasty child, a talker or a beginner on a phone walks into a copy of your world, does what he likes, and tells you what he did not understand. [How it works](https://salyys1.github.io/minecraftkit/player.html)

## Skills

Each skill has a finished example with downloads and source.

| Skill | What it does | Example |
|---|---|---|
| `mc-map` | Spawns, lobbies, arenas, islands, schematics, dimensions | [Four seasonal spawns](https://salyys1.github.io/minecraftkit/map.html) |
| `mc-shader` | Core shaders, post effects, Iris packs | [Season Shaders](https://salyys1.github.io/minecraftkit/shader.html) |
| `mc-model` | Blockbench models and animation | [Five animated models](https://salyys1.github.io/minecraftkit/model.html) |
| `mc-pack` | Textures, item models, fonts, recipes, loot | [Four Seasons Pack](https://salyys1.github.io/minecraftkit/pack.html) |
| `mc-rpg` | Classes, combat, quests, bosses | [SeasonBlades and SeasonQuests](https://salyys1.github.io/minecraftkit/rpg.html) |
| `mc-mythic` | Configs for MythicMobs, ModelEngine, MMOItems, Crucible and Nexo: write, check, repair | [Five bosses for MythicMobs and ModelEngine](https://salyys1.github.io/minecraftkit/mythic.html) |
| `mc-dialog` | Native menus and forms without a mod | [Four Seasons Dialogs](https://salyys1.github.io/minecraftkit/dialog.html) |
| `mc-build` | Plugin projects that build, test and ship | [Paper plugin template](https://salyys1.github.io/minecraftkit/build.html) |
| `mc-core` | Platforms, versions and loaders | [SeasonCore: one feature, three platforms](https://salyys1.github.io/minecraftkit/core.html) |
| `mc-core` with Minestom | A server that is one game, without Paper | [Petal Rush](https://salyys1.github.io/minecraftkit/minestom.html) |
| `mc-client` | What one player sees: fake blocks, holograms, cameras | [SeasonLens: a season for each player](https://salyys1.github.io/minecraftkit/client.html) |
| `mc-protocol` | Packets and codecs | [PacketScope: see your own packets](https://salyys1.github.io/minecraftkit/protocol.html) |
| `mc-nms` | Server internals behind a safe adapter | [NmsBridge: server internals, kept in a box](https://salyys1.github.io/minecraftkit/nms.html) |
| `mc-bot` | Headless players that test a server | [Season Parade](https://salyys1.github.io/minecraftkit/bot.html) |
| `mc-qa` | A pass or fail report for a plugin | [QA Report](https://salyys1.github.io/minecraftkit/qa.html) |
| `mc-ops` | Hosting, backups, deployment | [Season Server Kit](https://salyys1.github.io/minecraftkit/ops.html) |
| `mc-suite` | Seven companion command-line tools in one run | [Season Pipeline](https://salyys1.github.io/minecraftkit/suite.html) |

In Claude Code the same routes exist as commands, for example `/mc:map`.

## More made with the kit

- [Five boss fights and a slime king](https://salyys1.github.io/minecraftkit/bosses.html), with the plugin that runs them
- [Nine living skies](https://salyys1.github.io/minecraftkit/sky.html) that change on one command, without a mod or shader
- [Weapons that move in the hand, and a crate that bursts open](https://salyys1.github.io/minecraftkit/hands.html)
- [Six kill effects](https://salyys1.github.io/minecraftkit/kills.html), one of them a giant cat
- [Cutscenes](https://salyys1.github.io/minecraftkit/cutscene.html): a flight over the spawn and a boss entrance
- [Wild structures](https://salyys1.github.io/minecraftkit/wild.html) that generate by themselves in new land
- [Minimap, waypoints and a wardrobe](https://salyys1.github.io/minecraftkit/hud.html) for players without mods
- [A pixel interface](https://salyys1.github.io/minecraftkit/interface.html) for the ESC screen, menus and HUD, and [Moc](https://salyys1.github.io/minecraftkit/font.html), its own font

## MCP tools

The optional MCP server lets the assistant validate packs, render models, inspect plugins, look up APIs and run bots. It needs Python 3.10 or newer.

```json
{
  "mcpServers": {
    "minecraftkit": { "command": "npx", "args": ["-y", "minecraftkit", "mcp"] }
  }
}
```

[All tools with descriptions](https://salyys1.github.io/minecraftkit/tools.html)

## What is in this repository

| Folder | Content |
|---|---|
| `skill-wrappers/`, `commands/` | The skills and slash commands |
| `references/` | The guides the skills read |
| `scripts/` | MCP server, builders, validators |
| `data/` | Version, block and API catalogs with their sources |
| `showcase/` | Source of every example on the website |
| `site/` | Website sources; build with `python scripts/build_site.py OUT`; `scripts/film_landing.py` redraws the front page's pictures for devices without 3D |
| `bot/`, `bridge-plugin/`, `client-mod/`, `docker/` | Test bots and their companions |
| `npm/` | The installer |

## Work on the kit

```bash
python scripts/validate_kit.py
python -B -m unittest discover -s tests
npm --prefix npm run check
```

Python packages used by some tools: `numpy pillow pyyaml nbtlib lz4 xxhash httpx`.

## License

Free to use, change and share, also on servers that earn money. Two rules:

1. **Give credit:** `MCKit by SalyVn / Salyyy, https://github.com/SalyyS1/minecraftkit`
2. **Do not sell the files**, changed or unchanged, alone or inside a paid pack, map, plugin or setup.

Selling items, models or ranks inside your own server is fine, and what you design yourself with the tools is yours. Minecraft's own [EULA](https://www.minecraft.net/eula) still applies to what a server may sell.

Legal text: [LICENSE](LICENSE) for code (PolyForm Noncommercial 1.0.0 plus a permission for commercial use), [LICENSE-ASSETS](LICENSE-ASSETS) for maps, art and guides (CC BY-NC 4.0 plus the same permission).

Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft. Read [NOTICE.md](NOTICE.md) before redistributing the API catalogs.

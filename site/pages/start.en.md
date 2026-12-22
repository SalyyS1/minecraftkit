# Get started

You need Claude Code or Codex, and Node.js 18 or newer. The kit itself is free to install.

## 1. Install the skills

```bash
npx minecraftkit install --target claude
```

For Codex use `--target codex`, for both use `--target both`. Restart the assistant afterwards. Check the result with:

```bash
npx minecraftkit doctor
```

No Node.js? Copy the files yourself:

```bash
git clone https://github.com/SalyyS1/minecraftkit.git
mkdir -p ~/.claude/skills
cp -r minecraftkit ~/.claude/skills/minecraftkit
cp -r minecraftkit/skill-wrappers/* ~/.claude/skills/
```

## 2. Ask for something

Write what you want in plain words. The assistant chooses the skill. If you want to choose it yourself, name it.

```text
Use mc-map to build a small desert spawn with a market and an oasis.
```

```text
My server runs Paper 1.21.11. Make a plugin that gives players a daily quest in a dialog.
```

```text
Review this plugin for Folia: ./build/libs/shop.jar
```

Good requests say three things: the Minecraft version, where it runs (Paper, Fabric, vanilla) and how you will know it is right. Leave out what you do not care about.

| You want | Skill |
|---|---|
| A spawn, lobby, arena or landscape | [mc-map](map-building.md) |
| Swaying leaves, a new sky, water, post effects | [mc-shader](shaders-and-rendering.md) |
| Blockbench models and animation | [mc-model](model-craft-playbook.md) |
| Textures, item models, fonts, recipes, loot | [mc-pack](resource-and-data-packs.md) |
| Classes, skills, bosses, quests | [mc-rpg](rpg-feature-design.md) |
| Menus and forms without a mod | [mc-dialog](dialogs-and-client-actions.md) |
| A plugin project that builds, tests and ships | [mc-build](plugin-build-and-shipping.md) |
| The right platform, version or loader | [mc-core](core-platforms-and-versions.md) |
| Things only one player sees | [mc-client](client-and-projection.md) |
| Packets | [mc-protocol](packets-and-protocols.md) |
| Server internals | [mc-nms](nms-and-mappings.md) |
| Bots that test a server | [mc-bot](autonomous-bot-qa.md) |
| A pass or fail report for a plugin | [mc-qa](end-to-end-qa-pipeline.md) |
| Hosting, backups, deployment | [mc-ops](hosting-vps-sftp-ops.md) |

## 3. Add the MCP tools (optional)

Skills are instructions. The MCP server adds tools the assistant can run: a pack validator, a model renderer, plugin checks, bots. It needs Python 3.10 or newer. Put this in `.mcp.json` in your project:

```json
{
  "mcpServers": {
    "minecraftkit": {
      "command": "npx",
      "args": ["-y", "minecraftkit", "mcp"]
    }
  }
}
```

The full list is on the [MCP tools page](tools.html).

## Update or remove

```bash
npx minecraftkit@latest update --target claude
```

To remove the kit, delete `~/.claude/skills/minecraftkit` and the `mc-*` folders next to it (`~/.codex/skills` for Codex).

## When something goes wrong

**The assistant does not use the skills.** Restart it, then run `npx minecraftkit doctor`. Naming the skill in the request always works.

**Python was not found.** Only the MCP tools and scripts need it. Install Python 3.10 or newer; for models and maps also run `pip install numpy pillow`.

**The result targets the wrong version.** Say the exact version in the request, for example 1.21.11. Item, dialog and shader formats change between small releases.

Report anything else on [GitHub](https://github.com/SalyyS1/minecraftkit/issues).

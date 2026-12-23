# Get started

You need [Claude Code](https://claude.com/claude-code) or Codex, and [Node.js](https://nodejs.org) 18 or newer. The kit is free.

## 1. Set it up once

Open a terminal and run this one line. On Windows take the Command Prompt: press Start, type `cmd`, press Enter.

```bash
npx minecraftkit
```

It finds your assistant, installs the kit, looks at what your computer is missing and asks once if it may get it. That was the last command you have to type.

## 2. Say what you want

Open your assistant and paste this, or write your own:

```text
Use MCKit and make me a jungle temple spawn for my Minecraft server. Show me pictures first.
```

In Claude Code you can also start with `/mc`. Spelling does not matter, and any language works. Whatever you leave out, the assistant decides and tells you.

![Nine islands: lantern town, cultivation sect, Viking bay, Wild West town, candy island, toadstool village, heaven, abandoned hospital, Christmas market](media/start/themes.webp)

Nine first drafts, each from one sentence: a lantern town, a cultivation sect, a Viking bay, the Wild West, candy land, a toadstool village, heaven, an abandoned hospital, a Christmas market. You shape them from there by talking.

![The lantern town through the eyes of a player in Minecraft](media/start/lantern-town.webp)

And this is the game, right after the sentence "old town of Hoi An with lanterns and quests". Nothing was changed by hand.

## 3. Keep talking

| You say | You get |
|---|---|
| "show me" | pictures of everything: map, weapons, menus, effects |
| "make it darker", "bigger tower" | a new version, only the changed part is rebuilt |
| "undo", "go back" | the version before |
| "add a shop", "add a boss" | the new part in the same style |
| "let me try it" | a test server on your computer; join `localhost` in Minecraft |
| "put it on my server" | the files, install steps and help with the upload |
| "it's laggy", "it's broken" | paste the log or say what you see; the assistant looks for the cause |

The first time you want to play, the assistant asks if you accept the [Minecraft EULA](https://www.minecraft.net/eula). It also asks before it changes a real server.

## What happens behind the words

1. **Plan.** At most one round of questions, and only about things that change the result.
2. **Build.** Map, resource pack, dialogs, effects and plugin come from one project with one theme.
3. **Look.** The assistant checks the pictures, picks the weakest spot and fixes it, about three times.
4. **Try.** A local server starts with everything installed.
5. **Hand over.** One folder with the files, the steps and a list of what was not tested.

Everything stays in a normal folder on your computer. You can open, change or delete it.

## Good to know

- Examples and ready parts are made for Minecraft Java **1.21.11**. Say so if your server runs another version.
- Players do not need mods. Players who refuse the resource pack get a plain version of menus and HUD.
- You may use the results on a server that earns money. [The two rules](https://github.com/SalyyS1/minecraftkit#license): give credit, do not sell the files.

## If something goes wrong

**The assistant does not know MCKit.** Close it, open it again and write "Use MCKit" in your message.

**"Running scripts is disabled on this system".** That is PowerShell on a new Windows computer. Use the Command Prompt instead (press Start, type `cmd`), or type `npx.cmd minecraftkit`.

**The setup stopped.** Run `npx minecraftkit` again; it continues where it can.

**Something else.** Copy the message into your assistant first. If that does not help, tell us on [GitHub](https://github.com/SalyyS1/minecraftkit/issues).

## For developers

The steps are commands too: `npx minecraftkit new`, `build`, `look`, `check`, `try`, `undo`, `ship`. The [project guide](https://github.com/SalyyS1/minecraftkit/blob/main/references/project-workflow.md) describes files and options, and the [tools page](tools.html) lists the rest. To skip the questions during setup, use `npx minecraftkit install --target claude` or `--target codex`.

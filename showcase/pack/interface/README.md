# Pixel interface

Three complete interfaces for Minecraft Java 1.21.11, made by MCKit from short descriptions. Install one at a time: the hearts, bars
and buttons of the game exist once, so two editions would overwrite each other.

| Folder | Frames | HUD |
|---|---|---|
| `harvest` | carved timber, ivy, a sign on chains | hearts, shields, drumsticks in new shapes |
| `crypt` | a spine with skulls | two glass globes: health, and the score `crypt.mana` |
| `station` | bolted hull plates with light strips | slanted energy cells |

1. Put `NAME-data.zip` into `world/datapacks` and restart the world. Load `NAME-resources.zip` as a resource pack.
2. `/function NAME:show/home`, `hero`, `talk`, `places` open the dialogs. ESC shows the pause menu, G the server menu.
3. `/function NAME:show/shop`, `profile`, `skills`, `crate`, `quests`, `daily`, `settings` put a chest two blocks ahead; right click
   it. `/function NAME:show/all` builds the whole row. Vanilla has no command that opens a chest, a plugin can.
4. `/function NAME:show/hud` and `NAME:hud/hide`; `/function NAME:show/boss` and `NAME:boss/king/hide`.
   `/scoreboard players set @s NAME.quest 3` moves the quest note.

Before you change to another edition run `NAME:hud/hide` and `NAME:boss/king/hide`: boss bars are saved in the world and would show
empty boxes without the pack that drew them.

Clicks in the chests do nothing without a plugin, and items can be taken out: this is the picture, not the shop. For a plugin,
`pack.json` built with `pack_kit.py` gives `strings.json` with every title and the meaning of every cell.
Build it again or change it: `python build.py OUT` in `showcase/pack/interface` of the kit, or run the two JSON files through
`pack_kit.py build` and `dialog_kit.py build`.

---
name: mc-dialog
description: "Make server menus, ESC menu buttons, rule and welcome pop-ups, gift code and settings forms and NPC conversations in Minecraft that look like a game: skinned windows, portraits, typed text, shops, quest logs, skill trees, travel maps, daily rewards, made of native dialogs plus a resource pack, with a plain fallback. Vietnamese: menu sv, bấm esc ra menu, npc nói chuyện, bảng luật, bảng chọn nghề, nhập code quà. Also dialog registries, inputs, server links, custom click payloads, Quick Actions, Paper Dialog API, PlayerCustomClickEvent and safe input handling. Chest menus and HUD belong to mc-pack; the settings of a menu plugin such as DeluxeMenus to mc-ops."
---

# Minecraft Dialogs And Client Actions

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.
More than one of map, items, menus, dialogs, HUD and effects, or a look for a whole server: make a project instead, see `KIT/references/project-workflow.md`.

Build native dialog screens (Minecraft 1.21.6 and later), skinned with a resource pack, through a datapack or the Paper Dialog API.

## Workflow

1. Settle the target version, the languages, whether the server has or accepts a resource pack, and whether normal players must send free
   text. Free text needs a plugin; everything else works in a datapack.
2. Read what the task needs:
   - `KIT/references/dialogs-and-client-actions.md`: format, click rules, triggers, live values, Paper API, pitfalls. Always.
   - `KIT/references/dialog-skins.md`: `dialog_kit.py`, page and element fields, layout facts, conversations, NPC portraits (`portrait_kit.py`), ESC menu. For anything
     that should look designed. This is the default when a resource pack is possible. Choose `style` and `theme` for the setting first (fantasy,
     tech, stone, parchment, neon, minimal, lacquer): most settings need no art of your own.
3. Sketch the pages: what each shows, what each button and the Escape key do, which numbers are live, how it reads without the pack.
4. Skinned: write one description and run `python3 KIT/scripts/dialog_kit.py build menu.json OUT --preview`. Look at every preview, skinned
   and plain, in every language, and fix every `check:` line. Then write the game functions that the buttons call.
   Unskinned: write the dialog JSON yourself and use `/trigger` for anything a normal player clicks.
5. Run `python3 KIT/scripts/dialog_validator.py DATAPACK --pack RESOURCEPACK` and fix every error. Without a skin, leave out `--pack`.
6. Restart the world (`/reload` does not load dialog files) and click through every page as a player without operator rights: with the pack,
   without it, and at GUI scale 2, 3 and 4.

## Rules

- A dialog is not a guard. Players can send any trigger value or custom click payload at any time; every function checks again.
- Never put raw player text into a command or a macro line. Store it as data, or check it in a plugin.
- Every skinned page stays usable without the resource pack. Do not ship text that only exists as a picture.
- Generate glyph positions with the kit, never by hand. Do not copy Mojang textures; refer to them by their path.
- Important actions get a real button: clickable cards cannot be reached with the keyboard.
- Do not imitate login, launcher or payment screens, and do not ask for passwords. Keep the dialog warning button, Disconnect and Player
  Reporting visible and recognisable.
- Core shader effects (moving title letters) come from `mc:shader`; container screens, HUD and items from `mc:pack`.
- Do not replace a dialog with a chest menu without saying so; offer chat or a chest as the fallback for older clients.
- Report what you tested in a real client and what you only validated.

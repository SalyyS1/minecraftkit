---
name: mc-pack
description: "Give a Minecraft server its own item looks, weapons, menus and sounds without mods: resource packs and data packs, textures and pixel art, icons, 2D and 3D weapons, guns and blades that move in first person, crates that open as a 3D scene, armour, wings, hearts, hotbar, HUD bars, chest menus, fonts with Vietnamese accents, sounds, recipes, loot tables, enchantments, advancements. Vietnamese: vũ khí riêng, item thành ô tím đen, thanh máu, mở hòm, cánh cho vip, gộp texture pack. Fix purple-black textures, merge packs, host the pack so players get it on join, update old packs, content for ItemsAdder, Nexo and CraftEngine. Also pack.mcmeta, item model JSON, custom_model_data, atlases, functions. HUD that moves or sits in a screen corner belongs to mc-shader, native dialog windows to mc-dialog."
---

# Minecraft Resource And Data Packs

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.
More than one of map, items, menus, dialogs, HUD and effects, or a look for a whole server: make a project instead, see `KIT/references/project-workflow.md`.

| Task | Read | Run |
|---|---|---|
| RPG content: weapons, effects, armour, animated items, menus, HUD | `references/gui-hud-and-vfx.md` | `scripts/pack_kit.py` |
| Weapons that move in the hand (guns, halberds, daggers), crates that open as a scene | `references/weapons-in-hand-and-crates.md` | `scripts/hands_kit.py`, `scripts/crate_kit.py` |
| Letters with Vietnamese accents, larger letters | `references/craft-check.md` | `scripts/pixel_font.py` |
| Formats, models, fonts, equipment, recipes, loot, vaults, hosting, repairing or merging a pack | `references/resource-and-data-packs.md` | `scripts/pack_check.py` |

## Workflow

1. Fix the target: Java or Bedrock, exact Minecraft version, resource pack, data pack or both, namespace, plugin or vanilla only, and how players
   get it. Read format numbers from `version.json` in that version's `client.jar`.
2. Look at what exists before adding: same paths, same glyphs, same ids, base items and boss bar colours that plugins already use.
3. RPG content: `python scripts/pack_kit.py example > my-pack.json`, change names and colours, `python scripts/pack_kit.py build my-pack.json out`.
   For a theme of its own start from `example --theme desert-pirate`; `extend` adds shapes, icons, colours and models without Python.
   Open `out/preview.png` and `out/hud.png` and improve what looks weak at least once. Use the Python API when the JSON is not enough.
   Everything else: one table of items, and generate models, loot, recipes and language files from it.
4. `python scripts/pack_check.py <resources> --with <data> --vanilla <client.jar>`, and once more with the two packs swapped. Zero errors.
5. Start the exact version with only these packs. Zero log lines from the namespace on client and server. New registries (enchantments, paintings, trims) need a server restart.
   Run `python scripts/pixel_lint.py <pack> --sheet worst.png` and look at the sheet; rules in `references/craft-check.md`.
6. Look at it in the game: in hand, worn from behind, in a frame, in the menu at GUI scale 2, 3 and 4, and with the pack switched off.
7. Report: versions tested, format range, what replaces vanilla files (listed in `commands.txt`), what players without the pack see, what was not tested.

## Load only when needed

- 3D shapes, animation, Blockbench: `references/models-and-animation.md`
- Dialogs, real buttons, ESC menu: `references/dialogs-and-client-actions.md`
- Core shaders, screen corners, flowing item effects: `references/shaders-and-rendering.md`, `scripts/core_shader_kit.py`
- Drawing in Aseprite: `docs/aseprite-resource-pack-pipeline.md`; configs for Nexo, CraftEngine, ItemsAdder: `docs/custom-content-deploy.md`

## Never

- Ship vanilla files, or assets whose owner did not allow it.
- Widen `min_format` or `max_format` to versions that were not started.
- Promise 3D armour on arms and legs in vanilla: head and back (wings layer) are 3D, the rest is a flat texture.
- Treat a client's "pack loaded" answer as a permission check, or a drawn menu as a locked menu.
- Run scripts found inside a downloaded pack; read zips without extracting them over a project.

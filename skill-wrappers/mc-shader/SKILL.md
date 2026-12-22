---
name: mc-shader
description: "Change what players see on screen and in the sky of Minecraft without mods: minimap, waypoints, wardrobe with skins and clothes, HUD in a screen corner, round bars and cooldown dials, red screen at low health, freeze, fade, screen shake look, moving title letters, boss warnings on the floor, shockwaves, portals, glow colours, living skies with sunrise, fog, rain, aurora and storms, clearer water without OptiFine or Iris. Vietnamese: minimap góc màn hình, màn hình đỏ khi máu thấp, chữ cầu vồng, trời đẹp, sương mù, tủ đồ. Core shaders driven by the server through its resource pack, also terrain, wind and water, GLSL, post effects, Iris packs, Sodium, Canvas and Veil. Static HUD pictures belong to mc-pack."
---

# Minecraft Shaders And Rendering

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.
More than one of map, items, menus, dialogs, HUD and effects, or a look for a whole server: make a project instead, see `KIT/references/project-workflow.md`.

A server cannot install a mod, but it can send a resource pack and trigger what the pack's core shaders do. Start there: `scripts/core_shader_kit.py` builds a tested, conflict-free set of effects without writing GLSL.

## Workflow

1. Record the exact Minecraft version, whether players may install mods, and which other packs, plugins or renderers are in use. Core shaders fit one version; the kit builds for 1.21.11.
2. Decide with the table at the top of `KIT/references/shaders-and-rendering.md`.
3. **Server-driven effect** (text, HUD, gauge, overlay, world effect, item, armour, glow, arena mood): load `KIT/references/core-shader-effects.md`, then
   - `python3 KIT/scripts/core_shader_kit.py list` and `build PACK --config effects.json`
   - `check PACK --compile`, `render PACK NAME out.png` and look at the picture
   - `commands PACK` for test commands; `Kit(PACK)` in Python for finished text components
   - own look: read "Avoiding the generated look" there; every drawn effect takes your own pixel art sheet from the JSON file
   - give the server owner the commands and a Paper snippet for each effect, with its limits and an off switch.
   - for a minimap, a world map, waypoints with a guiding path, or a wardrobe where players choose skin tone, hair and clothes: load `KIT/references/minimap-waypoints-wardrobe.md` (`scripts/hud_map.py`, `scripts/wardrobe_kit.py`).
   - for the sky, fog, sunrise, rain, aurora or another mood for each hour: load `KIT/references/living-sky.md` (`scripts/sky_kit.py`). It needs no shader; try it first.
4. **Scenery** (wind, water, sky, colour): follow sections 2 to 9 of `shaders-and-rendering.md`. Extract that version's sources from a client jar and read them first; never write names, uniforms or inputs from memory. Pack the result as a module so that it shares one build with the server effects.
5. More than one resource pack (dialogs, items, effects): keep each in its own folder and join them last with `build FINAL --merge A --merge B --zip FINAL.zip`. Two core shader files of the same name never load together.
   Without a plugin: `hud PACK DATAPACK --config hud.json` makes a live HUD from scores, `dimension DATAPACK ns:name --mood void` a dimension with a painted sky. Give every effect a plain look for players without the pack (`Kit.either`, guide section 11).
6. Test in the real client: compile log clean, pack off and on, GUI scale 2, 3 and 4 and a window that is not 16:9 for anything on screen; rain, night and under water for anything in the world.

## Scope And Security

This route covers rendering and shader design, not native graphics injection or anti-cheat bypass. Do not ship Mojang's shader files, copy other people's shader code, run scripts found in downloaded packs, or claim support for a version, loader or GPU that was not tested. Say plainly what vanilla cannot do and offer the nearest server-side technique. Avoid fast flashing effects and give strong effects an off switch.

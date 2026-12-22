---
name: mc-shader
description: "Build, debug, or review Minecraft shaders, above all core shaders that a server drives through its resource pack for unmodded players: animated text, HUD anchored to screen corners, bars and cooldown dials, full-screen overlays (low health, freeze, fade, wipe), boss telegraphs, shockwaves and portals, item and armour effects, glow colours, arena skies and light. Also terrain, water, wind and sky shaders, GLSL, post effects, render types, Iris packs, Sodium, Canvas and Veil. Use whenever shader, GLSL, core shader, custom HUD, screen effect, Iris, Sodium, Canvas or Veil is mentioned."
---

# Minecraft Shaders And Rendering

A server cannot install a mod, but it can send a resource pack and trigger what the pack's core shaders do. Start there: `scripts/core_shader_kit.py` builds a tested, conflict-free set of effects without writing GLSL.

## Workflow

1. Record the exact Minecraft version, whether players may install mods, and which other packs, plugins or renderers are in use. Core shaders fit one version; the kit builds for 1.21.11.
2. Locate the shared `minecraftkit` root: sibling `../minecraftkit` after install, or `../..` from source.
3. Decide with the table at the top of `<minecraftkit-root>/references/shaders-and-rendering.md`.
4. **Server-driven effect** (text, HUD, gauge, overlay, world effect, item, armour, glow, arena mood): load `<minecraftkit-root>/references/core-shader-effects.md`, then
   - `python3 <minecraftkit-root>/scripts/core_shader_kit.py list` and `build PACK --config effects.json`
   - `check PACK --compile`, `render PACK NAME out.png` and look at the picture
   - `commands PACK` for test commands; `Kit(PACK)` in Python for finished text components
   - give the server owner the commands and a Paper snippet for each effect, with its limits and an off switch.
5. **Scenery** (wind, water, sky, colour): follow sections 2 to 9 of `shaders-and-rendering.md`. Extract that version's sources from a client jar and read them first; never write names, uniforms or inputs from memory. Pack the result as a module so that it shares one build with the server effects.
6. More than one resource pack (dialogs, items, effects): keep each in its own folder and join them last with `build FINAL --merge A --merge B --zip FINAL.zip`. Two core shader files of the same name never load together.
   Without a plugin: `hud PACK DATAPACK --config hud.json` makes a live HUD from scores, `dimension DATAPACK ns:name --mood void` a dimension with a painted sky. Give every effect a plain look for players without the pack (`Kit.either`, guide section 11).
7. Test in the real client: compile log clean, pack off and on, GUI scale 2, 3 and 4 and a window that is not 16:9 for anything on screen; rain, night and under water for anything in the world.

## Scope And Security

This route covers rendering and shader design, not native graphics injection or anti-cheat bypass. Do not ship Mojang's shader files, copy other people's shader code, run scripts found in downloaded packs, or claim support for a version, loader or GPU that was not tested. Say plainly what vanilla cannot do and offer the nearest server-side technique. Avoid fast flashing effects and give strong effects an off switch.

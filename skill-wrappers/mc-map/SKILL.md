---
name: mc-map
description: "Build Minecraft maps from blocks: spawns, lobbies, arenas, islands, mountains, underground halls, castles, cities, furnished buildings, landscapes and custom dimensions, exported as .schem or region files with previews and checks, and builds that generate by themselves in the wild (ruins, camps, dungeons). Vietnamese: làm map, spawn đảo bay, lâu đài, làng quê, đấu trường, thêm nội thất, công trình tự sinh. Use whenever a map, spawn, lobby, arena, terrain, schematic, WorldEdit or FAWE paste, build palette, interior, structure or datapack dimension is requested, or when an existing build should be reviewed or made more detailed. Taking an old world to a new version belongs to mc-ops."
---

# Minecraft Map Building

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.
More than one of map, items, menus, dialogs, HUD and effects, or a look for a whole server: make a project instead, see `KIT/references/project-workflow.md`.

1. Read `KIT/references/map-building.md` (plan, passes, export) and `KIT/references/map-detailing.md` (scale, palettes, the parts library, places a server needs, the report). For anything other than a floating island, and for carved walls, vaults, statues or castles, also read `KIT/references/map-types.md`. See the parts with `python KIT/scripts/map_details.py list` and `python KIT/scripts/map_carve.py`.
2. Settle purpose, size, version and output from the request. Choose theme, landmark, districts and palette yourself and state them in one line each. Choose a layout from `KIT/references/map-types.md`, write the plan with `scripts/map_plan.py`, let `check()` test it and `draw()` it; show the user the picture before any blocks when the map matters to them.
3. Write one Python file per map with `scripts/map_builder.py`, `scripts/map_details.py`, `scripts/map_scenes.py` (arena, rice fields, railway, food stalls, volcano, old tree) and `scripts/map_carve.py`. Use the ready parts first and write own shapes only for the landmark. Follow the passes: ground with levelled pads and graded roads, water, landmark, roads, districts, nature, life. Every building can be entered and has a furnished room; every spawn gets marks for portals, NPCs, crates, boards and a quiet corner.
4. Finish with `seal_water`, `firm_ground`, `thin_leaves`, `sweep`, `finish()`. `problems()` must be empty and `walkable()` must reach every mark.
5. Run `detail_report()` with the fitting `kind` and render the `.schem` with `scripts/map_shots.py` (offline, needs only numpy and Pillow) from above, from two diagonals, from below, at eye level, inside, and as a cutaway or plan. Look at the pictures, take the worst finding, fix it. Do this at least three times: the first complete version is half of the work.
6. Export `.schem` with the anchor on the spawn point, or region files plus a dimension datapack, and the decoration function from `save_entities()`. Test on a real server when one is available, and say plainly what was not tested.

Builds that should appear by themselves in new land (ruins, camps, dungeons): `KIT/references/wild-structures.md` with `scripts/structure_kit.py`.

To review a map somebody else built, run `python scripts/map_details.py report map.schem --at x,y,z` and answer with its findings in order of importance.

Do not regenerate or overwrite a map the user already approved: build the change separately and paste it in. Before pasting on a live server, confirm the target world and position and make a backup.

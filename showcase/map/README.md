# Four Seasons spawns

Four floating spawn islands for Minecraft Java 1.21.11, each 144 x 112 x 144 blocks, built only from vanilla blocks.
Every building can be entered and is furnished.

| Season | Landmark | Districts | Secrets |
|---|---|---|---|
| Spring | Great cherry tree on an islet | Red-gate avenue, tea house with raked garden, Mira's cottage and greenhouse, lantern maker and sweet shop, hill shrine, four-floor pagoda, stream that falls over the rim | Cave behind the waterfall, camp on the summit, jump course to a rock |
| Summer | Shell fountain; lighthouse on its hill | Harbour with pier, sailing ship and three huts on stilts, reef, terrace with tavern, map maker and fish hall, market, beach with surf shack | Smugglers' cave, wreck on the lagoon floor |
| Autumn | Clock tower with clockwork and belfry | Town hall, inn, bakery, smithy, barn, watermill, windmill, fields, orchard, graveyard | Crypt |
| Winter | Lit fir tree | Winter market, lodge, toy maker, bakery, observatory, frozen lake with igloo and ice arches, bath house with hot spring, sledge run | Crystal cave |

Players arrive at x 0, y 53, z 38 and look north to the landmark. The southern half of each plaza is free for events.

## Places for your server

`places.json` lists the coordinates of everything a plugin may need, for all four islands:

- `portal_<name>`: the tile in front of a warp gate (three on each island)
- `npc_<name>`: standing places for Mira, Koa, Rowan, Isolde and other figures
- `crate_vote`, `crate_daily`: reward crates
- `afk_<place>`: quiet corner with seats
- `board_<title>`: leaderboard, with the point where a reader stands
- every house and room, such as `bakery` and `bakery_kitchen`, and the secrets

The gates are decoration until you connect them with a portal plugin. Protect the area with your region plugin. The rims are
open: send players who fall below y 5 back to the arrival point, or close the rim with your border plugin.

## Install as schematics (WorldEdit 7.3+ or FAWE)

1. Copy `schematics/*.schem` to `plugins/WorldEdit/schematics/` (FAWE: `plugins/FastAsyncWorldEdit/schematics/`).
2. Stand in the air where players should arrive, with at least 55 blocks below you and 60 above.
3. Run `//schem load spring.schem`, then `//paste`. Undo with `//undo`.
   One paste covers 2.3 million cells: with less than 2 GB of memory, run `//clearhistory` between islands.
4. In an ordinary biome the autumn oaks and grass turn green. The dimensions below keep their colours.

## Install as dimensions with their own sky, light, music and snow

1. Stop the server and make a backup of the world.
2. Copy the folder `datapack/four-seasons` to `<world>/datapacks/`.
3. Copy the region files:
   - Vanilla, Fabric or single player: `dimensions/seasons/` to `<world>/dimensions/seasons/`
   - Paper 1.21.11: `dimensions/seasons/spring/region` to `<world>_seasons_spring/dimensions/seasons/spring/region`, and the same for the other three
4. Start the server and run `/function seasons:spring` (or `summer`, `autumn`, `winter`).
5. Once: run `/function seasons:decorate`. It places animals, the stand-in figures and the titles; `/function seasons:undecorate` removes
   them. With schematics, stand at the arrival point and run `/function seasons:decor/spring` instead.

Do not remove the datapack while the world still has these dimensions: the server will refuse to start.

## Shaders

The dimensions carry the season signal for the Season Shaders resource pack from the same website. With that pack on,
players see moving water, wind and an aurora. Without it nothing changes.

## Build them yourself

In a clone of the kit, with Python 3.10+ and numpy: `python showcase/map/build.py --regions --report`, then
`python showcase/map/make_pack.py`. Each island is one readable file, for example `spring.py`, that calls the kit's library
`scripts/map_details.py`. Change the seed, a style or a building and run it again. `--report` prints what still looks bare.

## Second example

In a clone of the kit, `showcase/map/khaz_tharn.py` builds a dwarven hold inside a mountain; its notes are in `khaz-tharn.md` beside it.

## Tested

Paper 1.21.11 build 133 with the vanilla 1.21.11 client: all four dimensions load and the log has no errors. Every house,
room, gate and secret can be reached on foot from the arrival point (checked by a path search over the blocks); only the end
of the jump course needs jumping. All four schematics were pasted with WorldEdit 7.4.2 and compared with the files: 596 to 600
of 600 blocks per island were identical, the others were plants, coral and paths that the game updates, and every sign, book,
shelf and banner kept its content. FAWE was not tried. In the winter dimension the drifting snowflakes also show indoors,
because they belong to the biome.

# Khaz Tharn

A dwarven hold inside a mountain for Minecraft Java 1.21.11, 128 x 128 x 128 blocks, built only from vanilla blocks.

Players arrive on the snow road at x 0, y 41, z 50 and look north at the gate wall with its two stone smiths. Behind the gate:

| Place | What is there |
|---|---|
| Great hall | Columns under a groin vault, the great forge, three lava falls behind bars, two crates |
| Throne room | Up the copper stair; the annals lie open on a lectern |
| Market | Four stalls around a well |
| Brewery | Casks, copper kettles and tables, north of the market |
| Hearthrow | A cave with three furnished houses |
| Mine | Winding tower, a timbered way down 23 blocks, the ore cave with its lava pool, and a secret |
| Forecourt | Three portal gates, leaderboard, notice board, camp sites |

`places.json` lists the coordinates for portals, NPCs, crates and boards. The gates are decoration until you connect them.

## Install

1. Copy `khaz-tharn.schem` to `plugins/WorldEdit/schematics/` (WorldEdit 7.3 or newer).
2. Stand where players should arrive, with 41 free blocks below you and 87 above. Run `//schem load khaz-tharn.schem`, then `//paste`.
   The mountain has straight sides: paste it against other rock, or into an empty world.
3. For the five figures copy `datapack/khaz-tharn` to `<world>/datapacks/`, run `/reload`, stand on the arrival point and run
   `/function khaz_tharn:decor`.

There is open lava behind bars and in the mine. Protect the area with your region plugin.

## Build it yourself

`python showcase/map/khaz_tharn.py` in a clone of the kit. One file; nearly everything in it is a call to a ready part from
`scripts/map_carve.py` and `scripts/map_details.py`.

## Tested

Paper 1.21.11 with the vanilla client: pasted with WorldEdit 7.4.2, 599 of 600 compared blocks identical (one wall joined itself
differently), all signs, banners and books kept their content, nothing leaked or melted with random ticks at 130 times the
normal rate. A path search reaches every room from the arrival point. FAWE was not tried.

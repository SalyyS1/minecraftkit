# Map building guide

For spawns, lobbies, arenas and landscapes made of blocks, on Paper and vanilla 1.21.11. This file covers planning,
ground, checks and export. Read `map-detailing.md` before you place the first building: it holds the detail library,
palettes, scale rules and the measuring tool. Read `map-types.md` as well when the map is not a floating island: halls in
rock, mountains, castles, cities, harbours, and carved walls.

## Pick the route

| You need | Use | Why |
|---|---|---|
| A spawn, lobby or arena with a theme | `scripts/map_builder.py` + `scripts/map_details.py`, one Python file per map | Repeatable, every block state checked, exports `.schem` and region files |
| An opinion on a map someone else built | `python scripts/map_details.py report map.schem --at x,y,z` | Numbers and a work list with coordinates |
| A change to a map built by hand | Build only the new part, `//paste -a` it in | Never regenerate approved work |
| Endless terrain | Datapack worldgen (noise settings, biomes, features) | A script writes a fixed area only |

Ask only for what you cannot infer: purpose, player count, size, version, which plugins handle portals and NPCs.
Decide the rest and say what you chose.

## The passes of a professional build

Work in this order. Later passes must not cut into earlier ones, and each pass ends with a look at the map.

| Pass | What you do | Done when |
|---|---|---|
| 1. Idea | One sentence, one landmark, four to six districts, a palette of 3 wall, 2 roof and 1 accent material | A stranger could name the theme from the silhouette |
| 2. Plan | Table of places with x, z, half sizes and ground level; roads as point lists; where water comes from and goes | Nothing overlaps on paper; every district has a road |
| 3. Ground | Height field, hills, `level_pad` under every building, `grade_road` under every road, cliffs, underside | No building needs a tall bare foundation; roads climb at most one block per block |
| 4. Water | Ponds, streams, falls, then `seal_water` | `problems()` reports no leaks |
| 5. Landmark | By hand, larger than anything else, enterable if it is a building | Readable from the arrival point and from every district |
| 6. Roads | `road(...)` with a firm centre, loose edge, curb and stairs | You can walk from arrival to every door without jumping |
| 7. Districts | Houses with rooms, yards that show the trade, server places | `walkable()` reaches every mark |
| 8. Nature | Large trees by hand, small ones by `grove`, slopes, shores, rocks, beds | No lawn wider than 12 blocks without a reason |
| 9. Life | Lamps, benches, goods, animals, signs with a sentence worth reading, two or three secrets | Every view from eye level has something near, middle and far |
| 10. Measure | `detail_report`, pictures, real server | The work list is empty or every remaining line is a decision |

Repeat pass 10 at least three times. The first complete version is about half of the work.

## Plan a spawn

- **Sight line.** Players arrive in the south and look north. The landmark stands 35 to 45 blocks ahead, twice as high
  as its neighbours. Keep the road 5 to 7 blocks wide and free. Frame it with one gate, not three. A bridge on the
  line rises half a block at most, or it hides the plaza.
- **Reading order.** From the arrival tile a player should see: the landmark, one sign or board, the portals or the
  signpost to them. Shops, crates and leaderboards come within the next 20 blocks.
- **Plaza.** Radius 18 to 22. Leave one half free for events, put stalls, benches and lamps on the other.
- **Districts** at 30 to 45 blocks from the centre, on different ground levels where possible.
- **Edge.** On floating islands lower the last 7 blocks of ground by 3 to 4 and let the rim get thin. Place the last
  building 6 blocks from the rim. Fences or cliffs stop players better than invisible walls; protect the region anyway.
- **Room for functions.** See the table in `map-detailing.md`: portals, NPCs, crates, boards, quiet corner, parkour.

| Players online | Map diameter | Plaza radius | Portals |
|---|---|---|---|
| up to 50 | 90 to 120 | 14 to 18 | 3 |
| 50 to 200 | 130 to 180 | 18 to 24 | 4 to 6 |
| more | several smaller spawns | 24 | as many as game modes |

These sizes are working rules, not limits of the game.

## Worked example

A small first version with one inn, a portal and a report. It runs as it stands, passes the checks, and the report then
lists what is still bare: plain floor, dark lawns, empty corners. That list is the input for the next round.

```python
import sys; sys.path.insert(0, "<minecraftkit-root>/scripts")
import numpy as np
from map_builder import Map, fbm, mix, smooth
import map_details as d

G = 50                                                         # height of the plaza floor
m = Map(112, 100, 112, seed=7)                                 # x and z are centred on 0; north is -Z
r = np.hypot(m.gx, m.gz)
edge = 48 + fbm(m.gx, m.gz, 26, 3, seed=1) * 7 - r             # distance to the rim
top = G + fbm(m.gx, m.gz, 26, 3, seed=2) * 3 * smooth(16, 28, r)
top = top + 12 * smooth(20, 4, np.hypot(m.gx + 26, m.gz + 28)) # one hill in the north-west
roads = {"avenue": [(0, 14), (0, 28), (0, 42)], "inn": [(13, -5), (20, -10), (26, -12)]}
for pts in roads.values():
    top = d.grade_road(m, top, pts, 5)
top = d.level_pad(m, top, 27, -20, 9, 7, G)                    # level ground for the inn
top = np.where(r < 15, G, np.where(edge < 7, top - (7 - np.clip(edge, 0, 7)) ** 1.5 * .2, top))
rock = d.strata(("stone", 5), ("andesite", 3), ("tuff", 2))
m.terrain(top, [("grass_block", 1), ("dirt", 3), (rock, 99)], where=edge > 0, under=d.hanging_rock(m, edge, G - 5, depth=34))
d.dress_cliffs(m, G - 5, lamps=4)                              # before anything is built

m.disc(0, G, 0, 14, mix(("stone_bricks", 4), ("andesite", 1)))
d.grand_tree(m, 0, G + 1, 0, "oak", 1.8, lanterns=5)           # landmark
pave, loose = mix(("cobblestone", 3), ("andesite", 1)), mix(("gravel", 2), ("coarse_dirt", 1), ("grass_block", 1))
far = np.minimum.reduce([d.road(m, pts, 5, pave, loose, stairs="cobblestone", seed=i) for i, pts in enumerate(roads.values())])
inn = d.house(4, 3, 2, "harvest", jetty=True, dormers=2, rooms=("tavern", ("bunks", "bedroom")), sign="The Oak", seed=3)
d.place(m, inn, 27, -21, "south", y=G + 1, name="inn")
d.portal_gate(m, -20, 20, "east", "ruin", label="Survival", y=G + 1)
d.npc_spot(m, 6, 24, "west", "Guide", y=G + 1)

wild = (edge > 4) & (r > 17) & (far > 5)                      # open ground, clear of roads
for i, (x, z) in enumerate(d.free_spots(m, wild, 16, 9)):
    if i % 2: d.boulders(m, x, z, 1.6, seed=i)
    else: d.grand_tree(m, x, m.ground(x, z), z, "birch", .7, seed=i)
for x, z, look in d.beside(roads["avenue"], 8, 4):
    d.lamp_post(m, x, z, look)
m.scatter([("short_grass", 6), ("oxeye_daisy", 1), ("fern", 1)], .5, wild)

d.seal_water(m); d.firm_ground(m); d.thin_leaves(m); d.sweep(m, (0, G + 1, 30))
m.finish()                                                     # joins fences, walls, panes, stair corners
spawn = (0, m.ground(0, 30), 30)
print(m.problems(), [k for k, ok in m.walkable(spawn, m.marks).items() if not ok])
print(d.report_text(d.detail_report(m, spawn)))
m.save_schem("spawn.schem", anchor=spawn)                      # stand on the spawn point, //paste
m.save_preview("spawn.bin", {"grass": "#7FB069"})
m.save_entities("decor.mcfunction", spawn, "spawn_decor")
```

Look at it without the game:

```
python scripts/map_shots.py spawn.schem out.jpg 25:20 205:28 top stand:0:51:30:180:0 "30:40!cut=60" plan:51 --tint grass=#7FB069
```

This draws the finished file with numpy and Pillow alone, about one second per picture: `yaw:pitch[:zoom]` flies around the map,
`stand:x:y:z:yaw:pitch` stands on a block (yaw 180 looks north), `!cut=Y` takes the roof off, `plan:Y` draws one floor,
`!night` and `!bright` change the light. Light, shadows and shapes are close to the game; textures are average colours, so
judge fine materials in the client.

## map_builder in one table

| Call | Purpose |
|---|---|
| `terrain(top, layers, where, under)` | Fill columns below a height field |
| `set`, `box`, `disc`, `blob`, `tube` | Primitives; `tube` follows a curve and turns logs; `set(..., data=)` stores block entity content |
| `scatter(items, density, where, on)` | Clustered plants, two-block plants included |
| `stamp(other, x, y, z, turn)` | Copy a module; `Map(..., module=True)` also cuts out the air you wrote |
| `marks`, `entities`, `data` | Named places, summoned decoration, signs, banners, books, shelves |
| `sign_text`, `banner_data`, `book_data`, `shelf_data` | Ready content for `data=` |
| `finish` | Join fences, walls, panes, bars, stair corners. Once, at the end |
| `problems` | Leaking water and lava, melting snow and ice, falling blocks, floating plants and lamps, loose signs, half doors and beds |
| `reach`, `walkable` | Where a player can walk; fences block, ladders, doors and water work |
| `one_way`, `close_traps` | Places without a way back to the spawn; raise their ground |
| `with m.level(y):` | Ground, props and plants see only what lies below y: caves, floors of a building |
| `melt`, `outside` | Remove snow and ice that lamps would melt; number of blocks lost beyond the border |
| `save_schem`, `save_regions`, `save_preview`, `save_entities` | Sponge v3, Anvil regions, web preview, datapack function |
| `load_schem` | Read a schematic back, for reports and repairs |

## Blocks with a catch

| Wish | What happens | Do this |
|---|---|---|
| Chests, beds, signs, banners, heads, pots, shelves | They need a block entity. `save_schem` and `save_regions` write one for every such block; other exporters often do not | Keep using the library's export |
| Red or orange trees | No autumn leaf exists; `oak_leaves` take the biome's foliage colour, birch and spruce do not | Set `foliage_color` in a custom biome, add wool and terracotta to the crown |
| Leaves stay | Natural leaves decay | `persistent=true`; set for you |
| Fences, walls, panes, stair corners | Files store the joined state; the game does not fix it on load | `finish()` before export |
| Waterfall | A source spreads sideways at the top | `waterfall()`, or `stream(within=, fall=)` over the rim. Give the fall a basin to land in |
| Sand or gravel over air | Falls when touched | `firm_ground()` |
| Coral as decoration on land | Coral blocks and fans turn grey at the first block update | Wool and terracotta in coral colours, or the `dead_` variants on purpose |
| A snowman | Two snow blocks under a carved pumpkin become a snow golem when a paste updates them | Make the middle block `white_wool` |
| `chain` | Renamed to `iron_chain` in 1.21.9 | Names are checked against the 1.21.11 list |
| Animals, armour, item displays | Not part of blocks | `save_entities()` writes an `.mcfunction` |

## Deliver

**Schematic.** `.schem` version 3 needs WorldEdit 7.3 or newer, or FAWE. Put the file in
`plugins/WorldEdit/schematics`, stand where the spawn point belongs, `//schem load spawn.schem` (type the extension:
WorldEdit 7.4 does not find the name without it), `//paste`. The anchor is the player's feet. Check the world's height
limits first. WorldEdit pastes no biomes from these files, so grass, oak leaves and water take the colours of the
target world. Each paste keeps an undo copy: 2.3 million cells need several hundred megabytes, so run
`//clearhistory` afterwards.

**Dimension.** Region files plus a small datapack give a spawn its own sky, light, biome and music. In 1.21.11 the look
is set through environment attributes in `dimension_type`: `visual/sky_color`, `visual/fog_color`,
`visual/sky_light_color`, `visual/sky_light_factor`, `visual/sun_angle`, `visual/star_brightness`,
`gameplay/sky_light_level`. With `has_fixed_time: true` and no `timelines`, the light never changes. Region folders:

| Server | Folder for dimension `seasons:spring` |
|---|---|
| Vanilla, Fabric, single player | `<world>/dimensions/seasons/spring/region/` |
| Paper 1.21.11 | `<world>_seasons_spring/dimensions/seasons/spring/region/` |

Dimensions are created when the world loads, so restart after adding the datapack. Remove the datapack only together
with the world: `level.dat` remembers its dimensions, and the server refuses to start when their type is missing.

**Entities.** Summoning works only in loaded chunks. Load them, wait, then run the function where its origin belongs:

```mcfunction
execute in seasons:spring run forceload add -72 -72 71 71
schedule function seasons:decor/place 5s
# decor/place.mcfunction
execute in seasons:spring positioned 0 53 38 run function seasons:decor/spring
execute in seasons:spring run forceload remove -72 -72 71 71
```

The function needs a datapack. For a schematic without a dimension this is enough, in `<world>/datapacks/decor/`:

```
pack.mcmeta                              {"pack": {"description": "Spawn figures", "min_format": [94, 0], "max_format": [94, 1]}}
data/spawn/function/decor.mcfunction     written by save_entities()
```

Run `/reload`, stand on the arrival point, then `/function spawn:decor`. The figures land exactly on their blocks wherever in
that block you stand. Format 94 belongs to 1.21.11; other versions need
their own number.

**Large maps** (above roughly 300 x 300) paste slowly. Use region files, or paste in parts with FAWE.

## Test

1. `problems()` is empty and `walkable()` reaches every mark. Parkour ends are the only allowed exception.
2. `detail_report()`: no empty or dark rooms, no loose pieces, every flat wall and thin tile explained.
3. Load it on a real server, wait until all chunks are drawn, and take pictures at eye level, inside every building
   type, from two diagonals and from below.
4. Break a block next to each pond, stream and sand cliff, and watch for spills and falls.
5. Paste the schematic in another world and compare a few hundred blocks with `execute if block`: updates show what the
   file alone hides (leaks, dying coral, plants that pop off). Check that signs still carry text and chests are visible.
6. Check the server log. Unknown blocks appear there as registry errors and turn into air.

## Mistakes made on the way

- `ground()` returns the top of a roof, or of a tree with wool leaves. Pass `start=` to look below it, and plant trees last.
- `ground()` is -1 outside the island, and things get built at the bottom of the world. The props test for it; test in
  your own code too.
- A house placed 3 blocks from the rim stands on a grey pillar. Move it inwards or lower the pad.
- A tree next to a door closed it. `free_spots()` keeps 6 blocks around every mark free; place hand-set trees with
  `grove()`, which skips occupied ground.
- Water washes plants away. Roots and vines under a lagoon bed looked closed in the file and drained the lagoon after the
  paste. `seal_water()` and `problems()` treat plants, snow and carpets as holes.
- Water painted "everywhere below sea level" also filled the outer cliff. Give water its own mask.
- Hollows close to the surface open windows in the mountain. Fill a slightly larger `blob(..., keep=True)` with rock first.
- Noise with the period of one block turned lawns into stairs. Keep feature size above 20 for ground people walk on.
- Light-blue sky and pale fog hide the underside of an island. A darker or warmer fog brings the shape out.

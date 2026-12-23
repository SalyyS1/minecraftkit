# Map building guide

For spawns, lobbies, arenas and landscapes made of blocks, on Paper and vanilla 1.21.11. This file is the way from a wish to a
finished map. `map-types.md` helps to choose layout and ground and holds caves, carved walls and castles; `map-detailing.md`
holds buildings, trees, props and the report.

## The way

| Step | You do | Tool | Done when |
|---|---|---|---|
| 1. Brief | One sentence, one landmark, who comes, what they need | words of the user | A stranger could name the theme |
| 2. Plan picture | Choose a layout, move its zones, show the drawing | `mckit.py plan`, `map_plan.py` | All rules are fine and the user agrees |
| 3. Massing | Ground, rock, water, walls, roads. No detail yet | `shape`, `raise_ground`, `hold_levels`, `pave` | Top view and arrival view already look right |
| 4. Buildings | Landmark first, then houses, then gates and stalls | `place`, `house`, `tower`, own code | `walkable()` reaches every mark |
| 5. Detail | Trees from large to small, bushes, beds, small scenes | `map_details` | Something near, middle and far in every view |
| 6. Light | Lamps, then lamps in dark places | `lamps`, `brighten` | No dark corner on a way |
| 7. Check | Problems, report, pictures, real server | `problems`, `detail_report`, `mckit.py look`, `try` | Every remaining line is a decision |

Do not skip step 2. A wrong plan costs one second to change there and a day after step 5. Repeat steps 3 to 7 at least three
times: the first complete version is half of the work. After each picture, name the weakest thing and change only that.

Which way to work:

| You need | Use |
|---|---|
| A spawn for a server project | `mckit.py new ...` writes `map/spawn.py` with a plan in it; edit that file |
| One map without a project | The example below, one Python file per map |
| An opinion on a map somebody built | `python scripts/map_details.py report map.schem --at x,y,z` |
| A change to a map built by hand | Build only the new part and `//paste -a` it in; never regenerate approved work |
| Endless terrain | Datapack worldgen; a script writes a fixed area only |

## 1. Brief

Ask only for what you cannot infer: purpose, player count, version, plugins for portals and NPCs. Decide the rest and say so.

| Players online | Map diameter | Main open place, radius | Gates |
|---|---|---|---|
| up to 50 | 120 to 170 | 12 to 15 | 2 to 3 |
| 50 to 200 | 170 to 280 | 15 to 20 | 4 to 6 |
| more | several spawns | 20 | as many as game modes |

## 2. Plan

A plan is data: zones (name, role, place, size, level), routes (points with levels, width), crags, water, small things.

```
python scripts/map_plan.py list                      all layouts, one line each
python scripts/map_plan.py draw canyon plan.png      drawing of one of them; --seed 1 mirrors it
python scripts/mckit.py plan                         drawing and rules for the map of this project
python scripts/mckit.py plan --options               every layout that suits the setting, side by side
python scripts/mckit.py plan --use ring              start spawn.py again with another layout; the old file is kept
```

"A small map", "bản đồ nhỏ", "spawn bến cảng nho nhỏ": the wish gets `yard`, beside water `cove`. Both have everything a spawn needs on about half of the ground.
A small island carries no tower for a large one: their landmark ends at most 34 degrees above the horizon, so all of it stands in the first view. `keel` in
the plan is the depth of a broad, lit underside; without it large islands get long spikes, which look like one black thorn below a small one.
`plan --use yard` makes the map of an existing project small.

What gives small ground life stands in `scripts/map_lively.py`: `quay()` and `square()` wear the paving and set down work and green, `boat()`, `lighthouse()`,
`beach()`, `fountain()`, `ladders()` out of the water. `map_plan.greeter()` finds the place for the guide beside the arrival, where a guest on a phone can touch him.

Show the drawing to the user before you build. It has the zones in the colour of their role with their level, white bars for
doors, steps where a route climbs, the view cone of the arrival, and a section from the arrival to the landmark.

**Numbers to plan with.** Measured on 19 professional maps, middle half and median. All of them are in
`data/map-layout-priors.json`.

| What | Usual range | Median | Meaning for your plan |
|---|---|---|---|
| Arrival to landmark | 51 to 89 blocks | 63 | Closer is a wall in the face, further is a toy |
| Landmark compared with other tall things | 2.5 to 4.9 times | 4.2 | Raise its ground as well as the building |
| Walking levels | 2 to 4 | 3 | A flat map looks like a model on a table |
| Step between two levels | 4 to 7 blocks | 5 | Less looks like a mistake, more needs a turn in the stairs |
| Largest open place, radius | 14 to 20 | 15 | One such place is enough |
| Fourth largest open place, radius | 9 to 13 | 11 | The others are clearly smaller |
| Open ground to walk on | 23 to 34 % of the map | 27 % | The rest is roof, rock, crown, water |
| Paved ways | 3 to 4 wide, main way 4 to 7 | 3.5 | Wide roads make a map look empty |
| Masses of 4 blocks and more | 42 to 136 | 80 | Many things close together, not few on a lawn |
| Symmetry | .33 to .62 | .48 | Balance the sides, do not mirror them |
| Sky in the first view | 1 to 7 % | 6 % | Walls, crowns or crags close the view on both sides |
| Rock below floating ground | 41 to 90 blocks | 66 | A thin plate looks cheap |

How maps end: 10 of 19 fall away as floating or cut-out rock, 5 end in water, 3 in rock or walls that rise, 1 is cut level.

**Rules that `check()` applies**, each message with its fix: every zone can be walked to with steps of one block; roads climb at
most .9 and bridges .5 per block; zones, routes and small things do not stand in each other; 60 % of the landmark is visible from
the arrival; it ends 14 to 44 degrees above the horizon and at most 35 degrees beside the first look; no gate beam covers it; an
arena is at least 24 wide; every npc has its own name.

Changing a plan:

| Wish | Change |
|---|---|
| Move a house | `x`, `z` of its zone, and the end of the route that leads to it |
| Raise a terrace | `level` of the zone and the level of every route point that lies in it |
| Another house | `Zone("smith", "house", x, z, 6.5, 8, level, "east")` that touches a road or a plaza of the same level |
| Longer stairs | More run between two route points, or one more point for a turn |
| Walls or slopes between levels | `blend=2` gives walls, `blend=6` slopes |
| A crag that hides the void | `(("round", x, z, 14, 12), 26)` in `rocks` |
| Remove the lake or river | `water=[]`. The basin becomes a meadow and boats stay away; take out bridges that lost their use |
| Taller landmark | The height in `landmark()`, and the last number of its zone (`"round", 60`) so that the rules know it. The map grows by itself |
| Wider street | `width` of the route, and move the houses beside it by half of the difference |
| Somebody in a room | `d.host(m, "inn/tavern", "Name", "what they do")`: finds a free tile, looks at whoever comes in |
| Somebody behind a stall | `d.stall_keeper(m, x, z, look, "Name", "what they do", y=...)` at the place of the stall |
| Animals that live | `d.lively(m, x, y, z, "cat")`: stays there, looks round, makes its noises. `d.creature` is a statue |
| A way out of the water | `p.ways_out(m, PLAN, site, LAND)` runs after the trees: steps or ladders with two lights, never further than 18 blocks to swim. A pond or wall of your own that comes later: call it again |
| Another person | A line in `spots["npc"]`: `(x, z, "south", "Coach Bran", "Gym")`: name, then what they do |
| More trees | `TREES = 2.0` at the top of `spawn.py`; `LAND["tree"]` changes the kind |
| A fighting ground | `Zone("ring", "arena", x, z, 16, 16, level, "south", "round")` and a route that ends at its edge. It is drawn, lit at the rim, and marked |
| A field | `Zone("field", "field", x, z, 15, 11, level)`; the crop is `LAND["crop"]`: rice, wheat, carrots, potatoes, beetroots |
| Level ground for your own building | Role `free`: nothing of the kit stands on it |
| Any extra place, position open | `p.add_place(PLAN, "railway", "free", 27, 6)` finds room and adds the road; None = no room |

Half sizes: a house of 3 x 2 bays needs 8 x 6 when it faces south or north and 6.5 x 8 when it faces east or west. A landmark
needs a circle of 14. Two gates need 10 x 8.

## 3. Massing

```python
m = PLAN.new_map()
site = p.shape(m, PLAN)                  # height field; site.wild = free ground, site.sight = blocks to the view line
p.raise_ground(m, PLAN, site, LAND)      # rock with ledges, soil, water, underside
p.hold_levels(m, PLAN, site, LAND)       # retaining walls, railings where one falls 3 blocks or more
p.pave(m, PLAN, site, LAND)              # roads with stairs, floors, bridges
```

Save and look now, before any building:
`python scripts/map_shots.py spawn.schem out.jpg 25:24 top stand:0:62:56:180:0`. When the empty ground is dull, trees will not
save it: add a level, a crag beside the landmark, a turn in the road.

`LAND` is the table of materials, see the worked example. It also takes `liquid` (`water`, `ice`, or `ember`, which looks like lava
and burns nobody), `rail` and `bridges="stone"`.

## 4 to 6. Buildings, detail, light

Order protects work: buildings, large trees, small trees, bushes, scenes, plants, lamps, snow. Later steps see the map as it is
and keep off what stands there. See `map-detailing.md`.

- **The view stays open.** Nothing taller than a bush within 12 blocks of the line from arrival to landmark, no giant tree within
  18, and no tree within 11 of the landmark itself. `site.sight` and `p.away(zone.form, m.gx, m.gz)` give these distances.
- **Something in front.** A third of the first view lies closer than 12 blocks: a gate 5 to 6 blocks ahead, eaves, a crown at the
  side, a rope bridge overhead. Use one of them, not all.
- **Reading order.** Landmark, one board, the way on. Shops, crates and leaderboards come within the next 20 blocks.

## 7. Check

1. `problems()` is empty and `walkable()` reaches every mark. Ends of a parkour are the only exception.
2. `detail_report()`: no empty or dark rooms, no loose pieces, every flat wall and thin tile explained.
3. Pictures: top, two diagonals, arrival, one per district at eye level, one inside each building type, one from below.
4. A real server: wait until all chunks are drawn, walk every way, read the log. Unknown blocks appear there and turn into air.
5. Break a block next to each pond, stream and sand cliff, and watch for spills and falls.
6. Paste the schematic in another world and compare a few hundred blocks with `execute if block`. Signs still carry text?

Pictures without the game, about one second each: `yaw:pitch[:zoom]` flies round, `stand:x:y:z:yaw:pitch` stands on a block (yaw
180 looks north), `!cut=Y` takes the roof off, `plan:Y` draws one floor, `!night` and `!bright` change the light. Light and
shapes are close to the game; textures are average colours, so judge fine materials in the client.

## Worked example

All steps in one file. It runs as it stands and passes the checks; the report then lists what is still bare. That list is the
input for the next round.

```python
import sys; sys.path.insert(0, "<minecraftkit-root>/scripts")
import map_details as d
import map_plan as p

PLAN = p.make("terraces", seed=4)                              # or a Plan(...) of your own; print(PLAN.text()) gives its source
assert not p.check(PLAN), p.check(PLAN)
LAND = {"top": "grass_block", "soil": "dirt", "rock": ["stone", "andesite", "tuff", "mossy_cobblestone"], "floor": ["stone_bricks", "andesite"],
        "path": ["cobblestone", "gravel"], "trim": "stone_brick", "wood": "spruce"}
m, G = PLAN.new_map(), PLAN.G
site = p.shape(m, PLAN)                                        # height field; site.wild = free ground, site.sight = blocks to the view line
p.raise_ground(m, PLAN, site, LAND)                            # rock with ledges, soil, water, underside
p.hold_levels(m, PLAN, site, LAND)                             # retaining walls, railings where one falls 3 blocks or more
p.pave(m, PLAN, site, LAND)                                    # roads with stairs, floors, bridges

q = PLAN.zone("landmark")
d.place(m, d.tower(6, 6, "stone", rooms=("guard", "dining", "library", "study", "alchemist", "observatory"), cap="beacon"), q.x, q.z, "south", y=G + q.level + 1, name="tower")
for i, h in enumerate(PLAN.of("shop", "inn", "house")):
    d.place(m, d.house(3, 2, 1 + i % 2, "harvest", roof=("gable", "cross", "hip")[i % 3], rooms=("living", "bedroom")[:1 + i % 2], seed=i), h.x, h.z, h.look, y=G + h.level + 1, name=h.name)
for x, z, look in PLAN.spots["portal"]:
    d.portal_gate(m, x, z, look, y=p.plan_feet(site, m, x, z), label=f"World {x}")

for x, z, look in PLAN.spots["npc"]:
    d.npc_spot(m, x, z, look, "Guide", y=p.plan_feet(site, m, x, z))

for i, (x, z) in enumerate(d.free_spots(m, site.wild & (site.near > 4) & (site.sight > 14), 26, 11, slope=2)):
    d.grand_tree(m, x, m.ground(x, z), z, "birch" if i % 5 == 1 else "oak", 1.5 if i % 6 == 0 else .7, seed=i)
d.undergrowth(m, site.wild & (site.sight > 5)); d.dress_slopes(m, site.wild)
m.scatter([("short_grass", 6), ("fern", 1), ("oxeye_daisy", 1)], .5, site.wild)
for x, z, look in p.lamps(m, PLAN, site):
    d.lamp_post(m, x, z, look, y=p.plan_feet(site, m, x, z))   # with y: on the ground, not on a roof above it

spawn = m.marks["spawn"] = PLAN.at("arrival")
d.seal_water(m); d.firm_ground(m); d.thin_leaves(m); d.sweep(m, spawn); d.tidy(m)
m.finish()                                                     # joins fences, walls, panes, stair corners; once, at the end
print(m.problems(), [k for k, ok in m.walkable(spawn, m.marks).items() if not ok])
print(d.report_text(d.detail_report(m, spawn)))
m.save_schem("spawn.schem", anchor=spawn)                      # stand on the spawn point, //paste
m.save_entities("decor.mcfunction", spawn, "spawn_decor")
```

## map_builder in one table

| Call | Purpose |
|---|---|
| `terrain(top, layers, where, under)` | Fill columns below a height field |
| `set`, `box`, `disc`, `blob`, `tube` | Primitives; `tube` follows a curve and turns logs; `set(..., data=)` stores block entity content |
| `scatter(items, density, where, on)` | Clustered plants, two-block plants included |
| `stamp(other, x, y, z, turn)` | Copy a module; the map grows when it is too low. `Map(..., module=True)` also cuts out the air you wrote |
| `raise_top(height)` | More room above for something you build by hand |
| `marks`, `entities`, `data` | Named places (short words a player can type: `spawn`, `castle`, `crate_daily`), summoned decoration, signs, banners, books, shelves |
| `sign_text`, `banner_data`, `book_data`, `shelf_data` | Ready content for `data=` |
| `problems` | Holes into the void, blocks cut off at the top, twins among the figures, leaking water and lava, melting snow and ice, falling blocks, floating plants and lamps, loose signs, half doors and beds |
| `reach`, `walkable` | Where a player can walk; fences block, ladders, doors and water work |
| `one_way`, `close_traps` | Places without a way back to the spawn; raise their ground |
| `with m.level(y):` | Ground, props and plants see only what lies below y: caves, floors of a building |
| `melt`, `outside` | Remove snow and ice that lamps would melt; number of blocks lost beyond the border |
| `save_schem`, `save_regions`, `save_preview`, `save_entities`, `load_schem` | Sponge v3, Anvil regions, web preview, datapack function, reading back |

## Blocks with a catch

| Wish | What happens | Do this |
|---|---|---|
| Chests, beds, signs, banners, heads, pots, shelves | They need a block entity. `save_schem` and `save_regions` write one; other exporters often do not | Keep using the library's export |
| Red or orange trees | No autumn leaf exists; `oak_leaves` take the biome's foliage colour, birch and spruce do not | Set `foliage_color` in a custom biome, or add wool and terracotta |
| Fences, walls, panes, stair corners | Files store the joined state; the game does not fix it on load | `finish()` before export |
| Waterfall | A source spreads sideways at the top | `waterfall()`, or `stream(within=, fall=)` over the rim, with a basin to land in |
| Sand or gravel over air | Falls when touched | `firm_ground()` |
| Coral on land | Turns grey at the first block update | Wool and terracotta in coral colours |
| A snowman | Two snow blocks under a carved pumpkin become a snow golem | Make the middle block `white_wool` |
| `chain` | Renamed to `iron_chain` in 1.21.9 | Names are checked against the 1.21.11 list |
| Animals, armour, item displays | Not part of blocks | `save_entities()` writes an `.mcfunction` |

## Deliver

**Schematic.** `.schem` version 3 needs WorldEdit 7.3 or newer, or FAWE. Put the file in `plugins/WorldEdit/schematics`, stand
where the spawn point belongs, `//schem load spawn.schem` (type the extension: WorldEdit 7.4 does not find the name without it),
`//paste`. The anchor is the player's feet. Check the world's height limits first. WorldEdit pastes no biomes from these files, so
grass, oak leaves and water take the colours of the target world. Each paste keeps an undo copy of several hundred megabytes, so
run `//clearhistory` afterwards. Above 300 x 300 use region files, or paste in parts with FAWE.

**Dimension.** Region files plus a small datapack give a spawn its own sky, light, biome and music. In 1.21.11 the look is set
through environment attributes in `dimension_type`: `visual/sky_color`, `visual/fog_color`, `visual/sky_light_color`,
`visual/sky_light_factor`, `visual/sun_angle`, `visual/star_brightness`, `gameplay/sky_light_level`. With `has_fixed_time: true`
and no `timelines`, the light never changes. For a day that moves run `sky_kit.py attach` on the dimension type, see [living sky](living-sky.md). Region folders for dimension `seasons:spring`:

| Server | Folder |
|---|---|
| Vanilla, Fabric, single player | `<world>/dimensions/seasons/spring/region/` |
| Paper 1.21.11 | `<world>_seasons_spring/dimensions/seasons/spring/region/` |

Dimensions are created when the world loads, so restart after adding the datapack. Remove the datapack only together with the
world: `level.dat` remembers its dimensions, and the server refuses to start when their type is missing.

**Entities.** Summoning works only in loaded chunks. Load them, wait, then run the function where its origin belongs:

```mcfunction
execute in seasons:spring run forceload add -72 -72 71 71
schedule function seasons:decor/place 5s
# decor/place.mcfunction
execute in seasons:spring positioned 0 53 38 run function seasons:decor/spring
execute in seasons:spring run forceload remove -72 -72 71 71
```

Without a dimension, `<world>/datapacks/decor/` with `data/spawn/function/decor.mcfunction` and this `pack.mcmeta` is enough:
`{"pack": {"description": "Spawn figures", "min_format": [94, 0], "max_format": [94, 1]}}`. Run `/reload`, stand on the arrival
point, then `/function spawn:decor`. Format 94 belongs to 1.21.11; other versions need their own number.

## Mistakes made on the way

- A route that ends short of a zone at another level looked fine on paper and could not be walked. Let `check()` walk it.
- Heights rounded with `round()` gave steps of two blocks: Python rounds .5 to the even number. Use `floor(v + .5)`.
- A gate 29 blocks ahead covered the lower half of a pyramid. Gates belong 5 to 6 blocks in front of the arrival.
- Pillars of a high bridge stood in the view line. Narrow bridges get none.
- A wall built piece by piece climbed on itself: every piece measured the last one as ground. Give `curtain_wall(base=)`.
- Lamps without `y=` stood on towers and rope bridges: a prop without `y` takes the highest block of its column. In a map with a
  plan pass `y=p.plan_feet(site, m, x, z)`.
- `free_spots()` found nothing on wool, blackstone or concrete. Name such ground with `soil=[...]`.
- `ground()` returns the top of a roof, or of a tree with wool leaves. Pass `start=` to look below it, and plant trees last.
  It is -1 outside the land, and things get built at the bottom of the world.
- Roots and vines under a lagoon bed looked closed in the file and drained it after the paste. `seal_water()` treats plants, snow
  and carpets as holes.
- Noise with the period of one block turned lawns into stairs. Keep feature size above 20 for ground people walk on.
- Light-blue sky and pale fog hide the underside of an island. A darker or warmer fog brings the shape out.

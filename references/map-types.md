# Layouts, grounds and carved places

Second guide after `map-building.md`: which layout a plan starts from, which ground it stands on, and how halls in rock, carved
walls, castles and cities are made. The parts are in `scripts/map_carve.py` (`python scripts/map_carve.py` lists them) and work
together with `map_details.py`; buildings, trees, scale and the report are in `map-detailing.md`.

## Choose the layout

Choose by the first view the player shall have, then by what the place is for. `python scripts/map_plan.py draw NAME plan.png`
shows each one.

| Layout | First view | Good for | Landmark that suits | Watch out |
|---|---|---|---|---|
| `plaza` | Avenue, gate, open floor, landmark behind it | First servers, events, holidays | Large tree, statue, anything round | The commonest layout of all: give it a strong landmark |
| `street` | Eaves on both sides, goods, the landmark at the end | Old towns, night markets, western, neon | Bridge, shrine, saloon, tower | Bend at most 4 blocks to a side, or the end is hidden |
| `terraces` | Walls and stairs, houses one above the other | Mountain shrines, castles, winter towns | Pagoda, keep, lighthouse | Stairs change sides at each level; the middle stays free |
| `stairway` | One staircase, 11 wide, straight up over two terraces | "Stairway to heaven", mountain temples, processions | Anything tall and slim | Keep the axis empty; the sky behind the top is wanted |
| `village` | A gate, rice on both sides, a green, houses, an old tree | Vietnamese and other villages, farms, calm survival spawns | Communal hall, covered bridge, tree | Fields are wet: people walk on the banks |
| `ring` | Water, a bridge, the landmark alone on its island | Fairy tales, sweets, lagoons, calm lobbies | Wide things: cake, mushroom, tree | Much sky: crags outside close the view |
| `harbour` | Pier, ships, houses rising round the bay | Pirates, fishing towns, vikings | Lighthouse, long hall | The land has to hold the water on every side |
| `canyon` | Rock left and right, a rope bridge overhead | Jungle, wild west, horror, hell | Temple, asylum, gate | Dark: light the ledges, keep crowns off the view line |
| `courtyard` | Pool, stairs, a front in the middle | Palaces, deserts, schools, hospitals | Keep, temple, hall | Strict sides are right here; beds break the large floors |
| `islets` | A long bridge up to a higher island | Sky servers, magic, space | Gate of light, spire, tower | Every island needs its own reason to go there |

In a project the words of the wish choose it ("phố", "street", "terraces", "bậc thang" and "stairway" for the straight stair, "làng", "hồ", "lake", "canyon", "thung lũng",
"courtyard", "tứ hợp viện", "islets", "quần đảo"), or `--as "sakura terraces"`. Without such a word each setting takes one of its
own one to three, by a number made from the project's name: the same wish under another name can give another map, and the same
project always gives the same one. `mckit.py plan --options` shows them.

A layout is a start. Move zones, add your own, or write a new `Plan(...)`: when you do, choose one shape that is visible from
above (a line, a circle, steps, two walls), put the landmark where that shape points, and give the arrival a place slightly
apart from the busy part.

## Choose the ground

The plan makes its own ground: `raise_ground` with crags (`rocks`), basins (`water`) and a rim that falls away. `make(...,
mountain=True)` adds a ridge behind the landmark, `closed=True` gives round flat-edged ground for a dome. For maps that stand in
other surroundings, or without a plan, use a landform:

`land = c.landform(m, kind, level, ridges=, margin=)` returns height fields you may still change; `c.raise_land(m, land,
layers, rock)` fills them.

| Kind | Plan | Border |
|---|---|---|
| `plot` | Village, arena, shrine. Landmark in the north third, arrival in the south, wild strip all round | Straight sides. `margin=8` ends level, for pasting into a flat field |
| `mountain` | Gate or castle against the rock, forecourt of 40 to 60 blocks in the south, everything else inside | Give two or three ridges of different height; one lone peak looks like a tent |
| `cliff` | Town on the upper level, harbour or gate below, one road and one stair between them | `drop=` is the height; put the landmark at the edge |
| `valley` | Road and river along z, houses on the first ledge of both sides | Close both ends with a gate, a dam or a bend |
| `harbour` | Quay in the north, water in the south up to the border | Fill the water yourself with its own mask and keep a wall of rock or glass at the border |
| `underground` | No sky at all: a central hall, four rooms, loops between them | Solid rock on every side, at least 6 thick |
| dome | A city under the sea or under glass: glass, three blocks of water, glass, on a flat rim | Water swallows daylight and it does not come back below: the hall is dark. Put invisible `light[level=15]` blocks in a grid of five, after `finish()` and the marks. The game also sets arriving players on the roof: projects correct that, a plugin has to teleport them |
| `city` | Flat. Blocks of 24 to 32, streets 7 wide, alleys 3, one square, one tower | End streets in gates, arches or house fronts, never in the open |
| `island` | One floating piece of land | The rim falls away |

A schematic is a box. Rock that reaches its side is cut straight there: paste it against other rock, hide the side
behind a second ridge, or keep it 4 blocks inside. `m.outside` counts blocks that were written beyond the border and
lost; trees and overhangs near the edge are the usual reason.

**Mountains.** `ridges=[[(x, z, height), ...], ...]` are crest lines; heights count from `level`. Keep `calm=` (a mask) over
every place that needs an exact face, for example the wall you want to carve. Rock layers come from `d.strata`, snow from
`snow=<height>`, loose stones at the foot from `c.scree`. Trees go on ledges: `free_spots(m, mask, n, gap, slope=2)`.

## Build underground

Do it in this order. Each step protects the one before it.

1. Plan rooms on paper: name, corners, floor y, height, and which tunnel joins which. Leave 4 blocks of rock between
   neighbours and make at least one loop, so that players need not walk back the same way.
2. Describe all rooms with one `Dig`. Nothing is cut yet.
3. `dig.shelter(land, rock=6)` lifts the mountain where a room would come too close to the air. Then `raise_land`.
4. `dig.cut()` lines all rooms, then removes the rock, then adds ribs, floors, cornices and stairs. It returns warnings:
   thin roof, room open at the side. Only the tunnel that is the entrance may appear there.
5. Outer wall: `gate_front(...).carve(...)`.
6. Large pieces: columns, forge, lava falls, casks. Then houses, furniture, props.
7. Light last: `brighten(m, spawn, 8)` hangs lanterns and sets glowing floor tiles until no reachable corner is dark.
8. `m.close_traps(spawn)` raises hollows a player could fall into and not leave; `dig.refresh()` moves room marks to free floor.

**Work on one level.** `ground()` looks down from the sky and would find the summit. Inside a cave, set the ceiling:

```python
with m.level(48):                                  # see only what lies below y = 48
    d.boulders(m, -30, 4)                          # also road, scatter, free_spots, flower_bed, grove, npc_spot ...
    d.place(m, home, -32, -19, "south", y=41)      # place() clears its own shape plus 2 blocks, not the rock above
```

Pick a y a little below the ceiling. Columns that are solid at that height count as wall.

| Vault | Looks like | Use for |
|---|---|---|
| `groin` | Two crossing pointed vaults per bay | Great halls, churches, markets |
| `barrel`, `pointed` | Tunnel ceiling | Cellars, long halls, gates |
| `dome` | Flattened dome | Throne room, square rooms |
| `coffer` | Flat with sunken fields | Libraries, temples |
| `flat` | Plain | Small rooms, modern bases |

A hall needs height: walls of 6 to 10 and a rise of half its width. Halls narrower than 20 do not need free columns.
For natural caves use `cave()`; leave them mostly empty and give them one light source with a colour, such as lava,
glow berries or amethyst. `tunnel()` takes points with different y and builds steps; keep the slope below one in two and
the height at 5 when `mine_frames()` hangs lamps in it.

## Carve a wall

A `Relief` is a depth map: every cell has a depth and a material. Ledges get stair mouldings by themselves.

```python
r = c.Relief(12, 20, "castle")                     # 25 wide, 20 high; u = 0 is the middle; shapes are mirrored
r.block(0, 0, 12, 2, depth=1, what="dark")         # plinth
r.pier(10, 0, 17, width=3, depth=2)                # pillar with foot, bands and capital
r.frame(0, 0, 2, 6, 3, rings=((2, 2), (1, 1)))     # stepped surround, drawn before the opening
r.arch(0, 0, 2, 6, rise=3, depth="open")           # the opening itself
r.niche(6, 5, 1, 4)                                # recess with a hidden light
r.emblem(15, "shield", 3); r.cornice(18)
r.carve(m, x, y, z, "south", back=4)               # middle of the wall, first block above the ground
```

`gate_front(half, height, order, gate=(half width, spring), emblem=)` is a finished front with two statue niches at
`u = +-front.statues[0]`. Use three to five depths; shadows do the work that texture cannot. Leave a third of the wall calm.

## Themes

An `order` holds the materials of carved work, a `style` those of houses. Change single fields with
`c.order_of("castle", cloth="green")` and `d.style_of("castle", color="green")`. Fields of an order: `body`, `dark` and `floor` (blocks or mixes), `edge` and `band` (families with stairs, slabs and walls, for mouldings and accent bands), `gold`, `light` (glowing block in niches and capitals), `lamp` (hanging lantern), `cloth` (wool colour), `bars`. Fields of a style: table in map-detailing.md.

| Theme | Order, style | Landmark | Goes with |
|---|---|---|---|
| Dwarven hold | `dwarven` | `gate_front` with two `colossus`, `great_forge` under a groin vault | `lava_fall`, `brazier`, `headframe`, `mine_frames`, `cask`, `still`; figures with `scale=.78` |
| Medieval castle | `castle` | Keep: `house(5, 4, 3, "castle", roof="flat", parapet="battlement")` | `curtain_wall(points, gate=)`, `tower(cap="battlement")`, market, stables |
| Gothic cathedral | `gothic` | Front with `emblem="rose"`, pointed hall 13 wide and 24 high | `column(kind="cluster")`, soul lanterns, graveyard |
| Desert, oriental | `temple`, `oriental` | `dome(kind="onion")` on a square hall | Flat roofs, courtyards with a pool, palms, awnings |
| Elven | `elven` | `grand_tree` grown around a tower, `dome(kind="pointed")` | `profile="bell"`, birch and willow, bridges, figures with `scale=1.1` |
| Ruins | `ruin` | A finished temple, then `ruin(m, box, amount=.45)` and `sweep` | Boulders, roots, one intact room as reward |
| Modern | `modern` | Glass tower: `house(..., roof="flat", parapet="glass", windows=("wide",))` | Straight streets, trees in planters, benches |
| Science fiction | `tech`, `scifi` | Round hall with a `dome` and a beam of glass | `coffer` ceilings, sea lanterns, one light colour only |

Castle in short: walls first, on ground levelled with `level_pad`; corner towers move 3 blocks inwards from the corner, so
that their doors open into the yard, and rise 5 above the wall; the gate faces the arrival road; the keep stands in the far
half on the highest pad. Cut a door from a tower to the wall walk with `m.box(..., "air")`.

```python
c.curtain_wall(m, [(-30, 24), (30, 24), (30, -24), (-30, -24), (-30, 24)], 9, gate=(0, 24))    # base= for walls on steps
for x, z in ((-27, 21), (27, 21), (27, -21), (-27, -21)):
    d.place(m, d.tower(6, 3, "castle", cap="battlement"), x, z, "north" if z > 0 else "south", y=G + 1, name=f"tower {x} {z}")
```

City in short: start from the layout `street`, fill each block with 4 to 6 houses that share a building line, vary height by one
floor between neighbours, and give each street one trade. Towers stand behind the houses, lower towards the arrival.

## Judge it

`detail_report(m, spawn, kind="underground")` (or `--kind` on the command line) uses other targets than for islands:

| Value | island | paved | city | underground |
|---|---|---|---|---|
| `bare_share` | up to .35 | .65 | .60 | .65 |
| `object_share` | from .15 | .12 | .18 | .12 |
| `dark_ground_share` | up to .12 | .05 | .05 | .03 |

Also read `halls`, `roof_holes` (daylight through the roof of a room: a building or a shaft cut it), `one_way` (places without
a way back) and `outside`. Pictures without a browser, from the finished file:

```
python scripts/map_shots.py hold.schem out.jpg 25:20 "30:55!cut=48" plan:44 stand:0:41:-5:180:-8
```

`!cut=Y` removes everything above Y, `plan:Y` draws one floor like a floor plan, `!bright` lifts dark interiors.
`save_preview(path, without=mask)` leaves blocks out of the web preview, for a view into the mountain.

## Traps

- **Copper turns green.** Unwaxed copper blocks, bars, lanterns, chains and bulbs weather in loaded chunks. Use the `waxed_` names.
- **Lava spreads** like water and sets wood alight. Keep it in a closed basin and wood 4 blocks away, or set
  `fire_spread_radius_around_player` to 0. `problems()` lists lava that would run.
- **Snow and ice melt** beside lamps: snow layers above block light 11, ice above 10. Ice turns into water that runs. `m.melt()`
  does it in advance; use `packed_ice` near light.
- **Campfires** hurt whoever steps on them. Put them on a bowl or behind a rail.
- **Statues** hide the wall behind them: carve the niche plain and spend the detail beside it.
- **Low ceilings**: chandeliers need 4 free blocks below them.

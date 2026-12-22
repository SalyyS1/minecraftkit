# Map detailing guide

How to turn a correct map into one that looks finished. Everything here is in `scripts/map_details.py`; call
`python scripts/map_details.py list` for the full catalogue. Plan, ground and export are in `map-building.md`; carved walls,
vaults, statues, castles and other parts of `map_carve.py` are in `map-types.md`.

## Why a build looks bare

| What you see | Cause | Remedy |
|---|---|---|
| Buildings look like boxes | Wall, posts and windows lie in one plane | Three planes: posts one block out, wall, glass. `house()` does this |
| Everything looks alike | One module stamped several times | Change bays, floors, roof, style and seed for each; turning is not enough |
| Empty lawns | Objects only next to roads | A small scene every 8 blocks: `free_spots()` plus a list of 6 to 9 makers |
| Doors lead nowhere | Interiors left for later | `rooms=` for each floor, `furnish()` for your own shapes |
| The building floats or sinks | Built on raw noise | `level_pad()` first, `place()` for foundation and steps |
| Roads are stripes | One block type, sharp edges | `road()`: firm centre, loose edge, curb stones, real stairs |
| Rock is grey noise | Even random mix | `strata()` for cliffs, `gradient()` for walls |
| Black corners at night | Lamps only along roads | One light per 60 blocks of open ground, one lamp per 25 blocks of floor |

## Scale

- A player is 1.8 high. Doorways are 2 or 3 high, rooms 4, halls 5 to 7, a shop street 5 to 7 wide.
- One bay of a wall is 4 blocks: one post and 3 of filling. Houses of 2 to 4 bays (9 to 17 blocks) feel right; 5 bays
  is a public building. `house(3, 2)` is 13 x 9 outside and 9 x 5 inside.
- A roof is 40 to 60 % of the height of a one-floor house. Use `steep` or `bell` for small houses, `straight` for wide ones.
- Trees: garden 7 to 9 high (`size` .5 to .7), street 11 to 14 (1.0), landmark 30 and more. Do not let a crown touch a roof.
- Steps between things people look at: 8 to 12 blocks. Lamps every 9 blocks, alternating sides.
- The landmark is at least twice as high as the next building in the same view.

## Materials

Three tones per surface: a main block (60 to 70 %), a close neighbour, an accent below 10 %, in clusters.

| Helper | For |
|---|---|
| `mix(("stone_bricks", 4), ("andesite", 1), size=2)` | Floors, plinths, walls. `size` is the cluster size; use about 1.2 for roofs and small surfaces |
| `gradient(dark, middle, light, y0=, y1=)` | Tall walls: mossy and dark below, clean and light above |
| `strata(("stone", 5), ("andesite", 3), ("tuff", 2))` | Cliffs and undersides: wavy, tilted bands |
| `bands(("white_concrete", 6), ("red_concrete", 6), y0=)` | Painted stripes, string courses |
| `weather(m, x1, y1, z1, x2, y2, z2, .25)` | Ageing a finished structure, more near the ground |

`STYLES` are ready palettes (also `undersea` and `sunken` for halls below the sea). Change single fields with `style_of("harbour", wall=..., color="orange")`. A field takes a block, a `mix(...)` or, where it says family, a name without its ending (`spruce`, `prismarine_brick`):

| Field | What it is | Field | What it is |
|---|---|---|---|
| `base` | plinth and foundation | `glass` | pane |
| `wall`, `upper` | filling between the posts, below and above | `light` | a lantern that can hang, not a full block |
| `frame` | posts and beams: a log, stem or pillar | `color` | wool colour of carpets, beds, banners |
| `wood` (family) | doors, shutters, stairs; all twelve woods work | `furniture` (family) | wood of the furniture, default `wood` |
| `roof`, `trim` (family) | roof; its edges and ridge | `hearth` (family) | chimney and fireplace |
| `floor`, `lining` | floor; ceiling under the roof | `plants`, `snow` | tuple of potted plants; True for snow on the roof |

Small parts (`market_stall`, `notice_board`, `bench`, `dock` ...) take `wood=` with any of the twelve woods.

| Theme | Style | Ground and roads | Trees | Accent |
|---|---|---|---|---|
| Japanese garden | `sakura` | grass, moss; stone bricks with andesite | cherry, birch, willow | pink, red gates, gold |
| Cottage garden | `garden` | grass, coarse dirt; gravel | birch, cherry | lime, flowers |
| Harbour, Mediterranean | `harbour` | sand, sandstone | palm, jungle | cyan, orange |
| Tropical huts | `reed`, `stilts=True` | sand, dock planks | palm | yellow, coral |
| Medieval village | `harvest`, `farm`, `stone` | podzol, coarse dirt; cobblestone | maple, birch, oak | orange, gold |
| Northern winter | `nordic`, `night` | snow, andesite; deepslate bricks | `fir(snow=.5)` | red, warm lanterns |
| Desert | `desert` | sand, red sand, terracotta | palm, acacia | copper, turquoise |
| Fairy forest, ruins | `elder` | moss, mud, rooted dirt | elder, willow, `size=2` | green light, mushrooms |

`map_carve` adds `dwarven`, `castle`, `gothic`, `oriental`, `elven`, `ruin`, `modern` and `scifi`; import it once and use them the
same way.

Choose one dominant hue, one contrast and one small bright accent. Biome colours of grass, leaves and water belong to
the palette. Look at the roofs together: they are the largest surfaces seen from arrival.

## Buildings

```python
inn = d.house(4, 3, floors=2, style="harvest", profile="straight", jetty=True, dormers=2, balcony=False,
              windows=("shutter", "bay", "box"), rooms=("tavern", ("bunks", "bedroom")), sign=("The Golden", "Pumpkin"), seed=12)
d.place(m, inn, -28, -27, "south", y=53, name="inn")      # marks: "inn", "inn/tavern", "inn/bunks", "inn/bedroom"
```

| Option | Values |
|---|---|
| `roof` | `gable`, `hip`, `cross` (second gable over the door), `pagoda` (lifted corners), `flat` (`parapet` = `wall`, `battlement`, `glass`); `over` = overhang |
| `profile` | `straight`, `steep`, `bell` (curved eaves), `gambrel` (barn), `low`, `pagoda`, or your own rise list in half blocks |
| `windows` | `shutter`, `box` (flowers), `wide`, `arch`, `bay`, `slit`, `lattice` (paper walls), `round`; used in turn |
| `door` | `door`, `arch`, `wide`, `gate`; `canopy`, `sign`, `wing=3` for a gabled porch |
| `rooms` | One name per floor. A pair splits the floor and needs 4 bays. `""` leaves it empty for you |
| `extras` | Wood pile, planter, barrels, bench, ivy on sides without windows |

`tower()` (spiral stair, lookout or lighthouse lamp), `pagoda()`, `greenhouse()` and `ship()` work the same way. For your
own shapes use `Roof`: add gables, hips and cones, and `build()` joins them, adds edges and a lining. `wall_stair()` climbs
the inside of a square shaft.

Special buildings need one thing no other building has: a water wheel, sails, a forge yard, a bell. Put the trade
outside as well: goods, tools, a cart, a sign.

**Rooms.** `furnish(m, x1, y, z1, x2, z2, "library", "stone", keep_free=[(x, z)])` fills any rectangle: living, bedroom,
bunks, kitchen, dining, tavern, library, study, smithy, shop, workshop, alchemist, storage, stable, florist, tea, guard,
observatory. It keeps doors, stairs and `keep_free` open, puts low pieces under windows and hangs lamps. Add your own
furniture to `PIECES` and rooms to `ROOMS`; the format is described above the table in the source.

**Own details.** Write in a local frame, then every part works in all four directions:

```python
s = d.Side(m, x, y, z, "east")                 # u to the right, h up, o towards the viewer
s(0, 0, 0, "lectern[facing=@]")                # @ out, ! in, < left, > right; also axis=> and rotation=@
s.fill(-1, 1, 1, 1, 1, 1, "oak_stairs[half=top,facing=!]")
```

## Landscape

| Part | Call | Remember |
|---|---|---|
| Terraces | `level_pad`, `retaining_wall`, `steps` | Two levels with a wall and a stair beat a slope |
| Underside | `hanging_rock`, `dress_cliffs` | Call `dress_cliffs` before you build: it carves |
| Slopes | `dress_slopes(m, wild)` | Rock where it is steep, soil at the foot |
| Water | `pond`, `stream(within=, fall=)`, `waterfall`, `shore`, `plant_water` | A stream needs a source, a way and an end. Islands: let it fall into an `islet(basin=True)` |
| Rock | `boulders`, `spire`, `islet`, `hollow` | One large rock with smaller ones, never single cubes |
| Trees | `grand_tree`, `fir`, `palm`, `grove` | The largest near places people visit; mix two species and three sizes |
| Beds, hedges | `flower_bed`, `hedge`, `garden_plot`, `pergola` | Three kinds of flowers per bed, tall ones in the middle |

## Small scenes

A scene is three to seven blocks that tell what somebody was doing: a cart half unloaded, a picnic, a net drying, a
sledge at the top of the run. Collect 6 to 9 makers and give each free spot the next one:

```python
wild = inside & (edge > 4) & (distance_to_road > 4.5)
makers = [d.boulders, d.blanket, d.fallen_log, lambda m, x, z: d.flower_bed(m, x, z, 3.5, 2.5), d.birdbath, d.cart, d.hay_stack]
for i, (x, z) in enumerate(d.free_spots(m, wild, 45, gap=7.5)):
    makers[i % len(makers)](m, x, z)
```

Props: lamp_post (arm, double, top, shrine, brazier, hook), bench, picnic, well, cart, market_stall (gable, slope, flat;
ten kinds of goods), signpost, notice_board, flagpole, banner_row, string_lights, campfire_ring, woodpile, hay_stack,
crates, laundry, beehives, tent, umbrella, rowboat, statue, net_rack, bridge, dock, fence_line. `beside(points, gap)` gives
places along a road with the direction that faces it.

**Stories and secrets.** Two or three per map: a cave behind a waterfall, a crypt, a chest at the end of a jump course.
Put the hint in a readable book (`lectern[has_book=true]` with `book_data`) near the landmark. A secret is worth finding
when it has light, a floor and one thing to read or open.

## Places a server needs

| Function | Call | Placing |
|---|---|---|
| Warps, portals | `portal_gate(shape=, label=)`: arch, moon, ruin, beam | A paved court within 25 blocks of arrival, 3 to 6 gates, each with its own colour. Mark `portal/<label>` is the trigger tile |
| NPCs, shops | `npc_spot(name=, role=)` | In front of the building of that trade, never on a road. Mark `npc/<name>`. The stand-in figure comes from `save_entities`; `scale=.78` makes a dwarf, `head=`, `robe=` and `Tags=[...]` change it. Delete it when your NPC plugin takes over |
| Crates | `crate_stand(label=)` | Two at the edge of the plaza with 2 free blocks all round. Mark `crate/<label>` is the crate block |
| Leaderboards | `leaderboard(title=, rows=)` | Beside the arrival road, facing it. Dark panel for holograms, signs as fallback |
| Rules, news | `notice_board(lines=)`, `signpost(texts=)` | Seen from the arrival tile |
| Quiet corner (AFK) | campfire ring, tea house, hot spring | Away from portals and crates, with seats and a view. Set a mark such as `afk/hot spring` |
| Parkour | `parkour(m, start, goals)` | Every jump is 3 to 4 blocks far and at most one up. Start next to a road |
| Safe edge | cliff, fence, or a teleport below the island | Say in the hand-over what happens to a player who falls |
| Event ground | half of the plaza, flat, 20 x 12 | Leave it empty on purpose and tell the report with `ignore=` |

Write `m.marks` to a JSON file for the owner: it is the list of coordinates their plugins need.

**Limits.** Block entities (signs, chests, banners, beds) cost the client most: stay below about 400 per spawn and avoid
fields of banners. Keep summoned entities below 30 and frozen (`creature(still=True)`). `thin_leaves()` removes a third of
the leaves in large crowns. Avoid redstone clocks, hoppers and flowing water that never settles. Campfire smoke and
falling-leaf particles are free enough for a dozen each.

## Read the report

`python scripts/map_details.py report map.schem --at 0,53,38`, or `detail_report(m, spawn)` in the build script. `--at`
uses map coordinates: x and z from the middle, y from the bottom. The targets below are for islands; for other maps add
`--kind paved`, `city` or `underground` (see `map-types.md`). The second line of the output names every value off target.

| Value | Good for a detailed spawn | If not |
|---|---|---|
| `bare_share` | below .30 (sand below .35) | More plants, litter, edge stones; second material on floors |
| `object_share` | above .15 | More scenes and trees |
| `thin_tiles`, `flat_areas` | 0 to 2, each on purpose | The line names the place; give it a use |
| `bare_walls` | 0, inner shaft walls excepted | Posts, niche, plinth, cornice |
| `empty_rooms`, `dark_rooms` | 0 | `furnish`, `hang_lamp`. Covered porches are listed too: a bench settles it |
| `furniture_per_room` | above 12 | Another `must` piece |
| `dark_ground_share` | below .10 | Lamps in the wild parts, not only on roads |
| `roof_holes`, `one_way` | 0 | A shaft through the roof of a room; a place players cannot leave: step, ladder or `close_traps()` |
| `loose_pieces` | 0 | `sweep()` removes crumbs up to 8 blocks |
| `repeats` | 0 | Another seed, size or roof |
| `block_kinds` | 120 to 220 | Below 80 looks plain; above 250 usually lacks a palette |

Measured on the four example islands of this kit, before and after they were rebuilt with this library:

| | spring | summer | autumn | winter |
|---|---|---|---|---|
| block kinds | 81 → 187 | 108 → 227 | 93 → 208 | 72 → 152 |
| object_share | 0.11 → 0.23 | 0.15 → 0.23 | 0.11 → 0.23 | 0.09 → 0.15 |
| bare_share | 0.24 → 0.17 | 0.42 → 0.35 | 0.28 → 0.29 | 0.16 → 0.23 |
| thin_tiles | 3 → 0 | 23 → 1 | 1 → 0 | 4 → 0 |
| largest flat area | 228 → 117 | 757 → 123 | 0 → 0 | 296 → 394 |
| bare walls | 0 → 0 | 0 → 0 | 7 → 5 | 0 → 0 |
| rooms | 3 → 18 | 4 → 20 | 3 → 19 | 4 → 8 |
| empty rooms | 3 → 2 | 0 → 2 | 3 → 1 | 2 → 0 |
| dark_ground_share | 0.81 → 0.11 | 0.60 → 0.03 | 0.64 → 0.06 | 0.69 → 0.08 |
| loose pieces | 47 → 0 | 1 → 0 | 3 → 0 | 7 → 0 |

The report cannot judge composition, colour or sight lines. Look at pictures for those: arrival view, two diagonals,
one picture per district at eye level, one inside each building type, one from below.

## Traps

- `free_spots`, `grove` and `ground` see the map as it is now. Order: buildings, large trees, scenes, lamps, plants, snow.
- Leaves mixed with wool count as solid ground for `ground()`. Plant such trees last.
- A stair needs 3 blocks of headroom over every step; a rail on the last step closes it.
- Curb stones and lamp posts next to the arrival tile end up on it. Clear 3 x 3 around the spawn point last.
- Shutters are open trapdoors and lean against the wall behind them; without the wall they float.
- Snowy roofs: `Style.snow` swaps two thirds of the roof for `smooth_quartz` stairs. Snow layers do not lie on stairs.
- Glass inside a natural cave looks like a hole. Use ice, amethyst or froglights.
- Too many mixes at full contrast turn a roof into camouflage. Keep the second roof material close and below 15 %.

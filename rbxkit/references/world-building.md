# Making a place that looks made by hand

`./world/make.luau` in a project makes the whole world from text. `rbx make` runs it, `rbx look` shows it, `rbx parts --world` lists every piece with its options. This guide says how to get from an idea to a place where a player stops to take a picture.

## The shortest way

Three lines give a finished place, because a plan brings ground, start, cameras and horizon when the world is still empty:

```lua
-- ./world/make.luau
local World = require("./kit/World")
local w = World.new({ style = "hearth", seed = 4 })
w:compose("village")
w:save()
```

Twenty lines give your own place. Copy this, then change one thing after the other:

```lua
-- ./world/make.luau
local World = require("./kit/World")
local w = World.new({ style = "island", seed = 7 })

w:land({ size = { 520, 520 }, water = 0, sea = 900, base = 7, shapes = {        -- the ground, first to last
	{ "hills", high = 3, wide = 60 },
	{ "plateau", x = -58, z = -70, r = 40, level = 24, edge = 10 },              -- the rock for the lighthouse
	{ "island", r = 170, shore = 34 },
} })
w:path({ { 0, 128 }, { 6, 70 }, { -6, 20 }, { -34, -22 } }, { width = 12 })      -- the main way, never quite straight
w:put("landmark", { x = -58, z = -72, face = { 0, 60 }, landmark = true })       -- one thing three times as high as the rest
w:sight({ 0, 118 }, { -58, -72 }, 26)                                            -- no tree may stand in this line
w:put("house", { x = 34, z = 8, face = { 0, 24 } })                              -- houses look at the way
w:put("shop", { x = 32, z = 50, face = { 12, 82 }, text = "Bait & Bread" })
w:put("stall", { x = -20, z = 44, face = { 2, 54 }, goods = "fish" })
w:put("well", { x = -16, z = 12 })
for i, p in { { -8, 100 }, { 14, 72 }, { -14, 30 }, { 6, -4 } } do               -- lamps take turns left and right
	w:put("lamp", { x = p[1], z = p[2], turn = i * 90 })
end
w:scatter("tree", { count = 22, gap = 17, groups = 8, ways = 12 })              -- clusters, not a sprinkle
w:scatter({ "bush", "rock", "grass" }, { count = 36, gap = 5, groups = 12 })
w:put("backdrop", { r = 480 })                                                   -- what one sees behind the edge
w:spawn({ x = 0, z = 118, face = { -58, -72 } })
w:eyes(1, "What a new player sees first", 0, 118, { -58, 40, -72 })
w:mood("golden")
w:save()
```

x runs to the right, z towards the visitor, y up, all in studs. A piece looks towards +z when `turn` is 0; `face = { x, z }` turns it to a place and is almost always what you want. Leave `y` away: every piece finds the ground, and houses, carts and tables level it for themselves.

## The order that saves work

1. **One sentence.** What is this place, and what do people do here? "You arrive by sea; the dock leads to a market, a path climbs to the light." When the sentence is empty, the place will be too.
2. **One style.** `sunny`, `island`, `hearth`, `lantern`, `neon`, `orbit`. Never two in one place.
3. **Ground**: large shapes first. Then **the landmark**, then **ways**, then **houses**, then **small things in groups**, then **lamps**, then **plants**, which keep away from everything that stands already.
4. **Marks** for the game, cameras, mood, `w:save()`.
5. `rbx look`, look at every picture, name the ugliest thing, repair it. Three rounds at least. The first version is never the good one.

## What published games do, and ours now too

Measured in 95 pictures of published games in December 2026. The kit keeps these by itself; keep them in your own pieces.

| Rule | Number |
|---|---|
| Plain colour on leaves, roofs, stone, timber, in two near tones. Photo materials only on large flat ground | four colours cover most of a picture |
| One roof colour for a whole town, roofs 50 to 58 degrees, eaves 2.6 to 3, edge boards 1 | half of the house is roof |
| Trunk 3 or more (5 in a deep wood), crown wider than half the height, eight or nine clumps | post 1, rail 0.6 |
| Where two grounds meet stands a thing | kerb stones 2.4 to 6.5 long, about 1.2 high; `kerb = false` on a way leaves them out |
| The world has a back: cliffs, woods, hills, walls, each row paler and none of them see-through | sky at most a quarter of the picture |
| One hero in the first view, seen from behind the player, at a third of the picture | he starts 9 to 17 degrees turned away from it |
| Nothing tall within 23 studs of the start and in the line to the hero | plans do it with `f:open(start, goal)`, you with `w:sight` |
| Small things in groups of three at a wall or kerb, then about 20 studs of nothing | trees 17 apart, 12 beside a way |
| In dark places one hue for walls, ground and air, no black, one lamp colour | in the city one window in eight above the second floor |

## Rules that do most of the work

- **One landmark.** Three times as high as the houses, seen from the start, on a rise if possible. Exactly one piece gets `landmark = true`.
- **One main way**, 10 to 16 wide, begins at the feet of a new player and points to the landmark. It swings; a straight line looks like a runway.
- **Three layers.** The place itself, a ring that closes it 60 to 200 studs away (`bowl`, `far-woods`, `ring-wall`, a town wall), pale shapes behind (`backdrop`).
- **Houses form a place.** They look at a square, a green or a street, each a step further back or forward than its neighbour. A house in the middle of a meadow looks lost.
- **Groups of three, not rows.** One large thing, two small ones, turned to each other. Nothing at all between the groups. Empty ground is part of the picture.
- **60, 30, 10.** One main colour, one second, a tenth for accents. The style file keeps it as long as you use its names (`"wall"`, `"accent"`) and never colours by hand.
- **Warm means people.** Windows, fires and lamps are warm, nature and shadow are cool. By night this alone leads players.
- **Something moves**: smoke, mist, water, a mill, flags, coins, birds. Three things are enough.
- **Fewer and larger.** When a corner looks cheap, take half of the things away and make one of the others twice as large (`scale = 1.6` for a tree, not for a house).

## Plans: whole arrangements

`w:compose(id, { x, z, turn, ... })` puts a tested arrangement into the world. Several plans may share one ground: call `w:land` or `w:plate` first and give each its place.

| Plan | What it is | Useful options |
|---|---|---|
| `plaza` | paved square, landmark in the middle, houses that close it | `r`, `houses`, `stalls`, `landmark` |
| `main-street` | street with a bend, shops on both sides | `long`, `bend`, `width` |
| `village` | houses around a green, gardens, field, landmark on a rise. In `hearth`: a paved market square below a castle hill, other houses with every seed | `houses`, `field`, `entry`, `climb`; hearth also `landmark`, `mirror`, `people` |
| `keep-square` | the market square below the giant stone knight, always the same place: inn, bakery, stall, a road up to him | `people`, `landmark`, `field` |
| `farm` | yard with barn, mill, fields, sheep, pond | `inside` |
| `harbour` | arrival by dock, quay with market, lighthouse on the cliff | `houses` |
| `camp` | clearing with fire, tents, cabin, lake | `tents`, `cabin`, `lake` |
| `night-lane` | wet square before the gate of a night market, open noodle bar, arcade, a lane of small shops | `text`, `people`, `wet` |
| `city-corner` | crossing between tall houses, noodles, cars, neon | `floors`, `cars`, `wet` |
| `orbit-garden` | round heart of a station: a gallery over a court with an old tree, rooms around it in which people work | `alarm`, `people` |
| `station-ring` | hall with reactor, corridors, greenhouse, hangar, bridge | `alarm` |
| `arena` | round floor, gates, seats, cover | `r`, `cover` |
| `stage` | stage with lights and screen, benches | `text`, `rows` |
| `obby-tower` | platforms around columns, every jump checked | `steps`, `up` |

`inside = false` makes houses without furniture and saves about a hundred parts each. `spawn = false`, `views = false` and `backdrop = false` switch off what the plan would add. The six finished places in `world/demos/` of the kit show how a plan becomes a place of its own: read the one of your style first.

## Ground

`w:land` makes soft terrain from a list of shapes, laid over each other from first to last: `hills`, `hill`, `mountain`, `plateau`, `valley`, `river`, `pond`, `terrace`, `island` (everything outside falls into the sea), `ring` (hills around the world, nobody sees its end), `cave`. Or give `height = function(x, z) return ... end`, or both. Materials come by themselves: grass, rock where it is steep, sand at the water, the look of the ways. `w:paint({ material = "Mud", x, z, r })` changes a spot, `w:level({ x, z, w, d })` makes room for something of your own.

`w:plate` makes flat ground of parts: `pattern` is `checks`, `tiles`, `slabs`, `planks` or `rings` (with `round = true`). `under = "cliff"` turns it into a floating island. Use it for `sunny`, `neon` and `orbit`.

Without water and caves, `w:land({ facets = true, ... })` makes the same land as large plain triangles of parts: a calm low poly lawn, few points where it is even and more where it bends. The style `hearth` does it by itself.

**Paving.** `kind = "paving"` for a way and `w:pave({ x, z, w, d, round })` or `w:pave({ x, z, r })` for a square lay uneven chipped stones in dark earth. All of them melt into one floor with one kerb around it, also where a way meets a square.

**Wet ground.** `w:wet({ x, z, w, d })` is ground after rain without any mirror: soft streaks in the colours of the shops and signs beside it lie under half transparent stones. A piece of your own tells its streak with `pen:shine(wide, reach, look)`. No other ground may lie below.

`w:path(points, { width, kind })`: `ground` is pressed into terrain, `slabs`, `stones`, `planks` and `strip` lie on anything, `road` has lanes and sidewalks. Paths come before plants and small things.

The end of the world is closed by one of these: a `ring` of hills with `far-woods` on it, a `bowl` of cliffs with a grass lid, a `ring-wall` around a deck, a sea (`sea = 900`) with `backdrop`, or walls.

## Pieces

More than 180, listed by `rbx parts --world`. In every style the same general names work and give the piece that fits: `house`, `shop`, `tree`, `bush`, `rock`, `grass`, `lamp`, `fence`, `wall`, `backdrop`, `landmark`. A few to remember: `gate`, `bridge`, `tower`, `ruin`, `arch`, `well`, `stall`, `sign`, `signpost` (its boards turn to places by themselves), `notice-board`, `campfire`, `tent`, `cart`, `dock`, `sailboat`, `person`, `string-lights`, `mist`, `fireflies`, `birds`.

Sets that belong together:

- **Timber village**: `inn`, `gable-house` (`far = true` is the cheap copy for the distance), `porch-cottage`, `chapel`, `tower-mill`, `round-tower`, `castle-gate`, `curtain-wall`, `stone-knight`, `knight-castle`, `bread-stall`, `bread-shelf`, `tiled-well`, `arrow-post`, `arm-lamp`, `inn-table`, `garden-beds`, `pumpkin-patch`, `pennants`, `dry-wall`, `old-tree`, `forest`. These houses are solid; for rooms with furniture take `timber-house`, `cottage` or `shop`.
- **Night street**: `city-block` with `kind` = `books`, `plants`, `games`, `sweets`, `laundry`, `radios` or `noodles` (what stands in its shop), `street-gate`, `bowl-sign`, `scooter`, `cable-pole`.
- **Rounded station**: `shell-wall`, `shell-window`, `shell-door`, `shell-bay` (a room behind it), `shell-corner`, `shell-pillar`, `low-wall`, `light-ring`, `ring-roof`, `garden-tree`, `rover`, `service-bot`. Wall parts are 16 wide and 14 high. Side by side they make a hall; n of them with `w = 2 * r * math.tan(math.pi / n)`, each turned to the middle, close a circle.

All of them take `x`, `z`, `y`, `turn` or `face`, `scale`, `name`, `seed`, `tag`, `set = { Attribute = value }`, `looks = { wall = "brick" }`. Lines such as `fence`, `castle-wall` and `hedge` take `points = { { x, z }, ... }`. Copies differ by themselves in size, turn and shade: leave `scale` and `turn` away for plants.

`w:scatter(id or list, { count, gap, groups, x, z, r, hole, ways, slope, within })` keeps off ways, houses, water and lines of sight. `groups` is what makes it look natural.

People: `w:mark("Npc", { x, z, turn, Id = "bram" })` keeps a place for one of the dressed people or creatures of the kit; `People.start()` brings them, `rbx look` draws them. For a crowd: `w:put("person", { pose = "wave", hat = "straw", job = "apron", item = "lantern", face = { 0, 20 } })`. Two or three who look at each other are better than five alone.

## Marks for the game

Behaviour hangs on tags and attributes, so decorating needs no code. `w:mark("Coin", { x, z, Value = 5 })`: names with a capital become attributes. `Coin`, `Checkpoint`, `Bounce`, `Goal`, `Mover`, `Conveyor` and `Kill` bring their own piece (`see = false` for an invisible one); `Zone`, `Shop`, `Prompt` and everything else become an unseen box of the size `w`, `h`, `d`. `w:put(..., { tag = "Shop", set = { Id = "bait" } })` gives a tag to any piece.

`w:eyes(number, "text", x, z, goal)` is the camera behind a player who stands at x, z, 7 to 20 degrees down; it looks for a free spot by itself, and `rbx look` draws the player. `w:view(number, "text", eye, goal)` stands exactly where you say. Number 1 is always what a new player sees first.

## The check

`w:save()` looks at the finished world and prints sentences with a place. `bad` must be repaired: a thing in the air or in the ground, large faces in one plane that flicker, doors of the wrong size, a blocked way, a hidden landmark, an open edge. `look` means: go there in a picture and decide. It cannot say whether the place is beautiful. That is your part.

## Signs that a place came from a machine, and what to do here

| Sign | Remedy |
|---|---|
| the light of an empty place | always a mood, see `light.md` |
| things sprinkled evenly over a meadow | `groups`, fewer things, empty ground between them |
| everything at right angles, same distance | `face` a point of interest, leave `turn` away, one bend in the street |
| four equal houses in a row | another piece, other `floors`, `text`, a gap with a tree |
| a huge flat field of grass around everything | smaller ground, hills, water, a second material |
| signs that say SHOP | a name with a person or a place in it: "Nettie's Nets" |
| nothing happened here before you came | a cart half unloaded, a ladder at a wall, a cat, boats of three colours |
| the best view is behind the player | turn the spawn, move the landmark |
| a photo of grass on a ball | plain colour, `pen:form("clump", ...)` |

## Own pieces, and real meshes

A piece is a table with `say`, `size`, `options` and `make(pen, o, w)`. The pen stands on the ground and knows the style: `pen:box(4, 1, 2, 0, 0, 0, "wood")` is wide, high, deep, x, y of the underside, z, look. `./world/kit/base/pen.luau` explains all of it in its head. Give `{ name = "Door" }` only to what somebody looks for; everything else stays `Part` ([names.md](names.md)). Never write a colour; `"wood-"` is darker, `"wood~"` another shade each time.

**Shapes instead of boxes.** `pen:form("clump", 6, 4, 6, 0, 8, 0, "leaf~", { pass = true })` is a worn shape in the plain colour of a look: `clump`, `skirt`, `trunk`, `root`, `stone`, `rock`, `cliff`, `mountain`, `mound`, `plank`, `beam`, `log`, `slab`, `cloud`, `tuft`, `reed`, `hewn`, `flag`, `fir`, `leaf-tree`, `dry-wall`, `tub`, `jar`, `stool`. y is its middle.

**Shapes from points.** `./world/kit/base/solid.luau` has triangles, round towers, cones, bent beams and `Solid.tiles`, a roof that is laid tile by tile and sags a little (`far = true` for houses nobody walks up to). Two wedges make any triangle.

**Whole meshes.** 322 pieces that Roblox gives away stand in `./world/kit/meshes.json` and are named by their number: nothing is uploaded, `w:put("car-taxi", { ... })` works at once; search the file for a word such as `barrel`. `w:put("tree-round", { tint = "#DFFFB4" })` lays a colour over the picture, `color = "#8FA0B8"` replaces it. A style exchanges its pieces of parts for them under `"finish"`; `World.new({ finish = false })` makes everything of parts. `data/meshes.json` of the kit also knows 363 free pieces called `cc0-...` and `apache-...`: they wait for an upload, so the kit puts its own piece of parts there. One family in one view: low poly never beside the ones called `real-`, `st-`, `lab-`.

Own meshes of a game: `./world/meshes.json` with `{ "oak": { "mesh": "rbxassetid://...", "texture": "...", "size": [14, 20, 14], "initialSize": [...], "licence": "CC0", "author": "...", "address": "...", "collision": "none" } }`. `initialSize` is the size the mesh was made with; a wrong one shows it stretched. Two traps: `CollisionFidelity` is never saved in a file (the kit writes `PhysicalConfigData`), and `Color` does nothing under a picture.

## What this kit does not do

No unions, no rooms with several floors to walk through, no interiors for city houses above the shop, no road with lanes that climbs. Numbers and measures: `data/measures.json`. A place with 2,000 to 7,000 parts is normal here; for weak phones use `inside = false`, `simple = true` for far trees and fewer `flowers` and `field`. The pictures of the kit come from its own renderer, which loads the shapes once from Roblox; before a release look at the place once in Studio.

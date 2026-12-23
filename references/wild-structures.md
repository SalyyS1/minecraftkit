# Wild structures guide

Builds that generate by themselves in new chunks of a normal world: ruins, camps, temples, dungeons. Vanilla and Paper 1.21.11,
one data pack, no plugin, no resource pack. The tool is `scripts/structure_kit.py`. Build the pieces with `map_builder.py` and
`map_details.py` (guides `map-building.md`, `map-detailing.md`) or take a `.schem`. The large example is `showcase/wild`.

## Which way

| The user says | Do |
|---|---|
| "Make my build appear in the world" (one .schem) | `structure_kit.py one mill.schem OUT --name "Old Mill" --where plains --every 500` |
| "Farmhouses all over the plains" | JSON with `{"house": {...}, "variants": 3}`, start from `structure_kit.py example` |
| "A village, a camp, a dungeon" | Python file with `kit(lang)`, several pools, joints between the pieces |
| "This building from my world" | `structure_kit.py cut WORLD/region x1 y1 z1 x2 y2 z2 out.schem`, then `one` |
| "A fixed spawn or arena" | Not this. Paste a map, see `map-building.md` |

Then always: `check` (offline, on slopes and in a river), `make`, copy the zip to `WORLD/datapacks`, **restart** the server. A
`/reload` is not enough for new structures. Only new chunks get them; for old land use `/function NAMESPACE:place/ID`.

## What the pack contains

| Part | Comes from | Use |
|---|---|---|
| `structure/*.nbt` | your pieces | blocks, chests, jigsaws, creatures |
| `template_pool`, `structure`, `structure_set` | `kit.place(...)` | choice, height, distance |
| `processor_list` | `age`, `loosen()`, `dig` | moss, cracks, gaps, brush finds; other in every copy |
| `loot_table`, `trial_spawner` | `kit.loot`, `kit.fight` | chests, fights |
| `advancement`, functions | automatic | name on the screen at the first visit, page of found places |

Commands afterwards: `/locate structure NS:ID` and `/function NS:place/ID` for operators, `/trigger NS_find` for every player
(distance and direction in chat, once in 30 seconds), `/function NS:remove` before the pack is taken out.

## A place in Python

```python
import sys; sys.path.insert(0, "<minecraftkit-root>/scripts")
import structure_kit as sk
from map_builder import Map

def room(name, onward=None):
    m = Map(9, 14, 9, module=True)                       # module=True: "air" you write is cleared in the world
    m.box(-4, 7, -4, 4, 12, 4, "stone_bricks"); m.box(-3, 8, -3, 3, 11, 3, "air")
    m.box(0, 8, 4, 0, 9, 4, "air")
    sk.legs(m, 7, 7)                                     # foundation: every column goes 7 blocks further down
    sk.chest(m, 2, 8, -3, "ruin")
    sk.joint(m, 0, 7, 4, "south", name="in", target="none")
    if onward:
        m.box(0, 8, -4, 0, 9, -4, "air"); sk.joint(m, 0, 7, -4, "north", onward, name="out", target="in")
    m.marks["room"] = (0, 8, 0)                          # check() wants every mark to be reachable on foot
    return sk.Piece(name, m, feet=8)                     # feet = height where a player stands outside

def kit(lang="en"):
    k = sk.Kit("ruins", "Old Ruins", lang=lang)
    k.loot("ruin", ["bread 1-3 *5", "iron_ingot 1-2 *2", {"item": "map", "map_to": "cellar", "name": "Another cellar"}], rolls="2-4")
    k.place("cellar", {"en": "The Cellar", "vi": "Căn Hầm"}, {"start": [room("front", "rooms")], "rooms": [room("mid", "rooms"), room("end")]},
            hint="Somebody swept the floor", where="hills", every=450, size=3, age="stone", chests="ruin", needs=("rooms",))
    return k
```

`python scripts/structure_kit.py check ruins.py --picture out.jpg`, then `make ruins.py OUT --lang vi`.

| Word of `place` | Meaning | Default |
|---|---|---|
| `where` | hills, plains, forest, taiga, desert, river, snow and more, or a list of biomes | plains |
| `every` | average distance in blocks. 300 is dense, 500 usual, 900 rare | 450 |
| `ground` | `surface`; `water` = feet are the water surface at sea level (y 63); or a fixed height | surface |
| `size`, `reach` | steps of the jigsaw (up to 20); blocks from the middle (up to 116, or 128 with `terrain="none"`) | 6, 80 |
| `terrain` | `beard_thin` lets the ground come up to the floor, `bury`, `encapsulate`, `none` | beard_thin |
| `age`, `gaps` | `stone`, `tuff`, `sand`, `path` or rows `[block, share, becomes]`; share of loosened blocks that are gone | none, .5 |
| `ends` | `{"rooms": "wall"}`: pool used when nothing fits any more | none |
| `needs` | pools that must appear in every copy; `check` counts them | none |
| `land` | False = also on water, coasts and in worlds with low ground | on land only |
| `chests` | loot table for every chest without its own | none |
| `dig` | `{"in": "gravel", "loot": "bits", "count": 2}` hides finds for the brush | none |

**Loot words**: `"bread 1-3 *5"` = item, count, weight. A dict adds `name`, `lore`, `enchant`, `wear`, `components`, and `map_to` for a
treasure map to another place of the kit. `always=[...]` is given every time.

## Joints

- A joint sits in the outer wall and looks out. Two joints meet when `target` of the first is `name` of the second.
- **Give entrances and exits different names** ("in", "out"). With one name for both, the game hangs up a hall by its back door.
- The child must lie completely outside of the box of its parent, or completely inside. The box is the whole piece: a roof edge, a
  tree crown or cleared air that sticks out over the joint makes the joint dead. `check` then says that a pool was never used.
- `look="down"` stacks pieces. The turn stays the same, so a spiral stair goes on.
- Between rigid pieces the joints have equal height. Next to a `follow` piece (path) the game takes the height of the ground: set
  the joint of the building one block above its ground layer, at `feet`.
- Door locked by a clue in another room: give each hall its own pool for that door. That is how a code and its book stay together.

## Look: why a place seems made by hand

| Rule | In the kit |
|---|---|
| One landmark, readable from 60 blocks: a turtle, a striped umbrella, a broken tower | Build it first, look at it alone |
| Variants differ in shape, not in colour: whole, split, fallen, overgrown | `_cut()` in `showcase/wild/tower.py`: one tower, four fates |
| Not square to the ground: paths follow it, every wagon has its own height | `follow=True` for paths, `_ground()` in `tower.py` |
| Nothing hangs: masonry goes down 8 to 12 blocks, earth narrows downwards | `legs(m, y, depth, block, taper=.32)` |
| Breaks have rubble below and no crumbs above | `drop_loose(m, feet)` after every cut |
| Rooms have a use, and one thing in them is odd | Four beds made, one bare, a packed chest |
| One short story in objects and at most four short pages | The code, the watch log, the letter behind the door |
| Four or five materials per place, one kind of light | Table at the top of `common.py` |

Different in every copy without risk: `loosen(m, share, where)` marks blocks on edges that carry nothing; the game removes a part of
them. Never use `block_rot` on a whole building: it also takes the block below a lamp or behind a ladder.

## Things that happen inside

| Wish | Call | Remember |
|---|---|---|
| Monsters that come back | `spawner(m, x, y, z, "skeleton")` | Dark place, 4 free blocks around |
| A fair fight for several players | `kit.fight("guard", "drowned", total=3, pay="prize")`, `trial(m, x, y, z, "guard")` | It has to see the player: no block on it |
| Everybody gets the treasure once | `vault(m, x, y, z, "treasure", key)`, the fight pays the same key | Key: `item`, `name`, `lore` as in the loot table |
| Mini boss | `fight` with `total=1`, `CustomName`, `attributes`, `equipment`, `Tags` | One trick with a warning, see `toll()` in `shrine.py` |
| Puzzle door | `lock(m, x, y, z, levers, "1010", (x1, y1, z1, x2, y2, z2))` | Works in all four directions, needs no redstone. A wrong set does nothing; the right one starts the door within half a second, it is open two seconds later and stays open |
| Shopkeeper, animals | `being(m, x, y, z, "llama")` | Fence them in |

## Pitfalls we really met

- **Nothing generates**: the world was not restarted, or you stand in old chunks. `/locate` finds only copies in the pattern of the
  world, never those from `/place`.
- One unknown word in a loot table or pool, and the server drops that file or refuses to start. `make` checks names; read the first
  log lines after a restart all the same.
- `exploration_map` wants the tag **without** `#`. With it the whole loot table is lost and the chest stays empty.
- `start_height` 0 puts the lowest layer into the top layer of the ground, not onto it. Feet at layer n need `1 - n`; the kit does it.
  All start pieces of a place share this number, so the kit gives them one depth.
- With `beard_thin` the game bends the ground to the **lowest layer** of a piece. A tower with a foundation 12 deep stood in a pit
  12 deep. The kit ends such pieces at the ground layer and turns the columns below into legs: a second template that the game
  stands on the ground column by column (`gravity`, 16 blocks). So `legs()` in your build says where support belongs, not how deep.
- Camps generated on lakes and coasts, on square plates of earth. The game knows no "not on water". The kit sets
  `dimension_padding` so that nothing may lie below y 64; `land=False` switches it off (needed in flat worlds and other dimensions).
- `visit` first reported wagons over holes. These were caves under a thin crust, and the floor had replaced the crust. Now only
  gaps that daylight reaches are reported.
- Traders climbed over a half-high counter and walked off. A gap one block high above the counter keeps them in and still shows them.
- With a stall three blocks deep the trader stood at the back wall, four blocks from the customer. In survival a player reaches three:
  nobody could trade. Give a trader one block to stand on, directly behind the counter, with fence gates on the other sides.
- Pillars stood between the middle of the hall and the levers of the door. Whoever pulls a lever must see all of them and the door.
  Keep that line free, leave two free blocks in front of each lever, and put a lamp beside it.
- The weapon in the hand of a monster counts on top of its own attack: `attack_damage` 6 and a trident gave 14 in the game. Ask with
  `/attribute ENTITY minecraft:attack_damage get` while the creature stands there, and choose the base after that.
- Trial spawners stay asleep in peaceful **and** when the game rule `spawn_mobs` is false.
- Ore veins, gravel and dirt patches are made after the structures and eat into `stone`, `andesite`, `granite`, `diorite`, `tuff` and
  `deepslate`, in walls as well. Build with bricks, cobblestone or the polished kinds; `check` prints a note.
- Processors cannot keep the facing of stairs. Age whole blocks only.
- Blocks are placed without updates: fences, walls and stair corners need their final state in the file (`Piece` calls `finish()`).
- Rooms under water: write "air" on purpose, keep walls closed and leave `dry=True`. Otherwise stairs and slabs take water in.
- `/function NS:place/ID` uses the height rules of the generator for the outer pieces. On land that somebody has flattened or raised,
  paths and wagons come out at the old height. Trees in the way stay: clear them first.
- The terrain adaptation works only when chunks are new. After `/place` the legs alone have to hold the building.
- A treasure map searches when the chest is opened. That can take a moment in unexplored land; keep `every` below 700 for such places.
- Do not rename `NS:ID` later. Worlds remember it in their chunks.

## Test

1. `check --seeds 16`: overlaps, floating blocks, short foundations, rooms without a way, empty or blocked chests, dead pools.
2. New world with the pack, `/locate`, visit three copies of each place. Then stop the server and let the kit look at all of them:
   `structure_kit.py visit places.py WORLD/region`. It compares each block with the plan and asks the questions of step 1 on real ground.
3. In the game: the name appears once, chests give items, the door opens with the right levers only, the fight ends and pays,
   `/reload` during the fight changes nothing. All four turns of a room without searching for them:
   `/place template NS:PLACE/PIECE ~ ~ ~ clockwise_90` (also `180`, `counterclockwise_90`).
4. Pull levers with a real click, in survival. A script that sends an absolute mouse position together with the click turns the head of
   the player, and the click lands on the floor. Compare `data get entity NAME Rotation` before and after, then blame the door:
   `/execute if block X Y Z lever[powered=true]` tells whether the lever moved at all.
5. A fight counts as tested when a player has won it with real strokes. `/kill` shows only that the spawner pays.
   Scripts: `data get` cuts long answers off with `...`. Ask for single values (`data get entity NAME Health`), otherwise a healthy
   player looks dead.

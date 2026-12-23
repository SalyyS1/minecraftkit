# Big worlds, endless ways, several places

Read this when a map shall be "huge", "endless" or "open world", for backrooms and mazes, or when a world has become too heavy.

## First ask: must it be big?

A player walks 16 studs a second. A way of 500 studs is half a minute. A map of 500 x 500 studs with something every 60 studs feels larger than an empty one of 4,000.

| They want | What it needs | Take |
|---|---|---|
| "a big map" | more to see on the way, a view into the distance | one plan of the kit, well filled, and `backdrop` (see `world-building.md`) |
| several countries or levels | borders one passes, another light on each side | several plans side by side, `Zones` for light and music |
| backrooms, a maze, a dungeon | ten rooms that fit together in many ways | rooms from a grid, see below |
| an endless runner, an endless road | pieces that come in front and go behind | pieces from a list, see below |
| "open world" for an RPG | a large ground, few full places on it | terrain 1,500 to 2,000 studs, five places, ways between them |
| digging anywhere, blocks to build with | an own storage for every changed cell | not in the kit. Offer digging in a fixed field |

Make **one corner finished** first and show it. Then the rest in the same quality.

## Streaming

Roblox sends only what is near the player. New projects have it switched on in `default.project.json`; no script can change it. It means:

- On the device a far part does not exist. `WaitForChild(name, 5)`, and `CollectionService:GetInstanceAddedSignal(tag)`.
- Whoever is moved far away needs ground first: `Arrivals.put(player, spot)`.
- A thing that must arrive whole: `Model.ModelStreamingMode` = `Atomic`.

The numbers and the savings stand in `performance.md`. A good measure: at most 500 draw calls in the fullest view, which `rbx check --only phone` estimates.

## Backrooms, mazes, dungeons

1. A grid with fields of 40 to 60 studs. Each room fills one field, with doors only in the middle of its sides.
2. Six to ten rooms, each with **one** thing that is remembered: a flooded one, one without lamps, one with a single chair.
3. The order comes from the seed (`w.random`), and a test walks from the start to the exit. A world without a way out is found by the test, not by the player.
4. The same room never twice in a row. After three empty rooms something must happen.
5. A light that is different at the way out. People follow light.

Made once by `make.luau` it costs nothing while playing. New for every round: the rooms as Models in `ServerStorage`, set together by the server at the start of the round (`Rounds`, `prepare`).

## Endless ways

- Pieces of 60 to 100 studs, all with the same entrance and exit. Twelve pieces are enough for a start.
- The server chooses the next piece and sets it 300 studs ahead. What lies 150 studs behind all players is thrown away.
- Harder by a table: the piece has the attribute `Hard` 1 to 5, the distance decides which may come.
- After each hard piece an easy one.
- Move the players back to the middle after about 10,000 studs, or give the way an honest end. Far from the middle the numbers of the engine become coarse and figures tremble.

## Several places in one game

One game can have more than one place (lobby, level 1, level 2). It costs waiting at every change, and each place is published for itself. Only take it when one place becomes too heavy for a phone, or when groups must play apart. The kit makes one place for each project; `TeleportService` is written by hand and can only be tried in the published private game. Say so before you begin.

## Try it

`rbx look --only map` shows the whole. `rbx walk` lets the person run through it. `rbx play` says which places cannot be reached. Measure the longest way: seconds of walking = studs / 16. Longer than 40 seconds without anything new: shorten it, or put something there.

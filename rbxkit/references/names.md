# Names

For everything somebody will read later: parts, models, folders, scripts, remotes, screens, sounds, variables. The person who opens the place in Studio must find the door within ten seconds and must be able to go on building by hand. That is the whole aim: no invented mistakes, and no claim about who made a thing.

## What people do

Counted in December 2026 in 15 finished places of Roblox, seven large maps of an open game and the code of 51 open games.

| What | How people name it |
|---|---|
| Plain parts | 59 to 62 of 100 are still called `Part` or `Wedge`; from 29 to 86 in most places, near zero in two |
| Parts with a name | One or two words: `Trunk`, `Branch`, `Seat`, `Handle`, `Base`. Seven of ten share their name with a neighbour |
| Models | Nearly always named, after the thing: `Bush`, `Door`, `PineTree`, `Wood Chair` |
| Capitals | `PineTree` most often, `Pine Tree` in the open maps nearly as often as one word. One way per place |
| Numbers | 7 to 14 of 100 names. Mostly without an underscore, from 1: `Checkpoint1`, `Drawer2` |
| Folders | One word for what lies in them: `Checkpoints`, `Sounds`, `Remotes`, `Effects`, `Doors` |
| Scripts | Two or three words, the thing first: `ConveyorScript`, `GameManager`. Hardly a module keeps its default name |
| Remotes | Verb and thing, or what happened: `JoinRace`, `PurchaseMade` |
| Inside of screens | Boxes, texts and buttons that a script changes: `Title`, `Amount`, `Close`, `BuyButton`. `UIStroke`, `UICorner`, `UIPadding` always keep their names |
| Welds, prompts, particles | 91, 92 and 68 of 100 keep the default name |
| Functions | Two words most often, verb first: `updateInventory`, `onCharacterAdded` |
| Comments | About 8 for 100 lines of code, short; most are no whole sentence |

## Rules

1. **A board nobody looks for stays `Part`, `Wedge` or `MeshPart`.** In a world of 300 plain parts or more, 30 to 80 of 100 may stay so. In a small model each part may have a name.
2. **Name what somebody looks for**: what a script finds, what moves, what players touch, what the person will want to change. `Door`, `Handle`, `Light`, `Sign`, `Screen`.
3. **Name the model, not each part in it.** `Bakery` with 60 parts called `Part` is easy to work on.
4. **Say what it is, in the words of a child**: `Roof`, not `UpperRoofGeometry`; `Window`, not `GlassPanelElement`.
5. **Copies share one name.** Twelve trees are twelve times `Tree` in the folder `Trees`. Number them only when the order counts: `Stage1` to `Stage30`.
6. **Sides only when both are needed**: `LeftDoor` and `RightDoor`. Never `RoofTrimNorth`.
7. **No prefix for all.** The folder says already where things belong.
8. **No word of the tools**: not the colour in the style (`Accent2`), not the kit (`KitFigures`), not `Segment`, `Element`, `Instance`, `Container`.
9. **Follow what is there.** In a place of somebody else take his way: `Old Tree` stays with blanks, `oldTree` stays small. Never rename his things unasked.

In code the [style guide of Roblox](https://roblox.github.io/lua-style-guide/) counts: `camelCase` for variables and functions, `PascalCase` for modules and services, `LOUD_SNAKE_CASE` for constants, whole words. Use the words every Roblox developer knows: `player`, `character`, `humanoid`, `root`, `camera`, `target`, `data`. A comment says why, not what; a heading for each function helps nobody.

## Before and after

| Reads like a program | Better |
|---|---|
| `AwningEdge_3`, `TrimNorth`, `WallSegment_12` | `Part` |
| `Plank_0` to `Plank_39` | forty times `Plank`, or `Part`, in the model `Dock` |
| `Accent2`, `Trim`, `Dark` (names of colours) | `Part`; `Door` when it is the door |
| `Harbour_Crate`, `Harbour_Boat`, `Harbour_Lamp` | folder `Harbour` with `Crate`, `Boat`, `Lamp` |
| `TreeInstance_04`, `LampContainer` | `Tree`, `Lamp` |
| `KitSounds`, `KitFilm` | `Mixer`, `Cutscene` |
| `MainMenuContainerFrame` | `Menu` |
| `handlePlayerCoinCollectionEvent` | `collectCoin` |
| `RE_01`, `RemoteEvent_BuyItem` | `BuyItem` |
| `local told`, `local fresh` | `lastHint`, `firstCoin` |
| `-- This function gives the player coins` over `giveCoins` | nothing |

Plain words that fit almost every place: *Floor, Wall, Roof, Door, Window, Frame, Handle, Stairs, Rail, Post, Beam, Shelf, Table, Chair, Sign, Light, Lamp, Trunk, Branch, Leaves, Bush, Rock, Water, Path, Base, Top, Wheel, Seat, Button, Screen.*

## What a script may rely on

- **Tags and attributes first.** `CollectionService:GetTagged("Coin")` still works after somebody renames or moves the part. The kit finds coins, goals, shops and doors this way.
- **A name only inside one model**, and only for few things: `model:FindFirstChild("Handle")`. Never for one of forty `Part`.
- **Never a number in a name as data.** The price, the owner and the stage are attributes: `Stage = 4`.
- **Names Roblox needs exactly**: `HumanoidRootPart`, `Head`, `Humanoid`, `leaderstats`, `Handle` in a `Tool`.
- **Names the kit needs exactly**: in a figure of loose parts `Head`, `Torso`, `Body`, `Arm`, `Hand`, `Leg`, `Face`, because `Motion` finds the limbs by them; `Touch` for the part of a piece that players touch.
- Before you rename, search for the old name in all files. `rbx check` finds what is left (`name-nowhere`).

In the world kit a part gets a name only when you give one: `pen:box(4, 7, 0.4, 0, 0, 0, "wood", { name = "Door" })`. Without `name` it stays `Part`. Models are named after the piece; `w:put("house", { name = "Bakery" })` says it better.

## The check

`rbx check` tells it as rule `invented-names`, always as a hint, never as a fault. It speaks when

- 12 or more things are numbered in a row with an underscore,
- of 300 or more plain parts fewer than 10 of 100 keep the default name, or more than 3 of 100 have names like `TrimNorth`,
- more than 60 of 100 names begin with the same word and an underscore (from 20 different names on),
- more than 15 of 100 names use words of programmers,
- five or more things carry a word of the kit.

It was silent about all 15 places of Roblox. Among 31 old open levels and eight maps of an open game it spoke about two, both times because nearly every part had a name. When the person wants it so, leave it: `"accepted": { "invented-names": "the builder names every part" }`.

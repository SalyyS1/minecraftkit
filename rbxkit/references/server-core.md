# The server: which part does what, and where a new feature goes

Read this before you write code that gives, takes, counts or decides something. `rbx parts` lists all modules, `rbx parts WORD` those about one word. The first lines of each file show how it is used: read them, do not guess.

## One question first

**Who decides?** Whatever other players can see, whatever is saved and whatever has a value is decided on the server. The player's device sends a wish ("buy boots") and shows the answer. Movement, camera, sound and effects belong to the device.

## Take it, do not write it

| The game needs | Module | Guide |
|---|---|---|
| to remember something between visits | `PlayerData` | `saving.md` |
| money of the game | `Wallet` | `money.md` |
| a shop for that money | `rbx add shop`, or `Shop` with `Screens/Shop` | `money.md` |
| things for Robux | `Purchases` (again and again), `Passes` (once) | `money.md` |
| a bag with things | `Inventory`, `Screens/Bag` | |
| eggs, chests, drops, a wheel | `Loot` with `Chances` | `money.md` |
| trading between players | `Trade`, `TradeDesk`, `Screens/Trade` | |
| something happens when a player touches a part | `Touch` with a tag | |
| platforms that move, belts, bounce pads | `Movers`, tags only | |
| checkpoints | `Checkpoints` | |
| areas: safe zone, shop, boss room | `Zones` | |
| rounds, votes, maps, teams, secret roles | `Rounds`, `Maps`, `Teams`, `Roles`, `Bots` | `rounds-and-players.md` |
| weapons, enemies, waves, bosses | `Combat`, `Damage`, `Crowd`, `Waves`, `Walker` | `enemies-and-fights.md` |
| skills, powers, special moves; something carried on the back | `Abilities`, `Carry` with `PlaceRules`, `PlayerStates` | `abilities.md` |
| land of one's own to place things on | `Plots` with `PlotRules` | |
| things that grow while the player is away | `Growth` | |
| quests, presents for coming back, badges | `Quests`, `Daily`, `Achievements` | |
| a ranking | `Leaderboard`, `Screens/Board` | |
| gift codes | `Codes`, `Screens/Codes` | |
| a shop or an event that changes by the clock | `Season` | |
| numbers that change while the game runs | `Live` | |
| words for the owner in the chat | `Commands` | |
| to know where new players leave | `Steps` | `first-minute.md` |

Not in the kit: vehicles that players drive, endless dug-out worlds, boats with physics. Say so before you begin, and offer the nearest thing that is ready: a ride on a fixed way with `Movers` or `Path`, digging in fixed blocks, a boat that glides along a line.

## The way of a new feature

1. `rbx parts WORD` and `rbx add`: is it there already?
2. **Numbers** into `Shared/Config/NAME.luau`, **things and texts** into `Shared/Content/NAME.luau`.
3. **Rules** as plain functions into `Shared/Rules/NAME.luau`. They do not touch `game` or `workspace`, so a test in `tests/NAME.test.luau` plays them in a moment.
4. **What is said** between player and server: one line in `Shared/Messages.luau`.
5. **What is kept**: one field in `Data/Template.luau`.
6. **The service**: `src/ServerScriptService/Services/NAME.luau` with `start()`, and its name in `Main.server.luau`, behind `Data`.
7. **What the player sees**: a file with `start()` in `Client/Controllers` or `Client/Screens`, and its name in `ORDER` of `Main.client.luau`.
8. **What it looks like in the world**: a piece or a mark in `make.luau` with the tag the service looks for.
9. `rbx make`, `rbx check --fast`, `rbx play --fast`. Then look at the picture.

A small feature needs only some of these steps, but in this order. A feature without step 7 exists only for you: nobody sees it.

## A service in one look

```lua
--!strict
-- What it is for, in one or two sentences.
local PlayerData = require("@game/ServerScriptService/Kit/PlayerData")
local Touch = require("@game/ServerScriptService/Kit/Touch")
local Wallet = require("@game/ServerScriptService/Kit/Wallet")

local Shells = {}

function Shells.start()
	Touch.on("Shell", { again = 60 }, function(player: Player, part: BasePart)
		if PlayerData.get(player) then
			Wallet.earn(player, "coins", 2, "Gameplay", "shell")
		end
	end)
end

return Shells
```

## Four habits

- **Numbers live in one place.** A price that stands in a script and on a sign is wrong in one of them tomorrow.
- **State lies in attributes, not in repeated messages.** `State.of("Round"):SetAttribute("EndsAt", ...)` reaches also those who join later. Never put a secret there.
- **A start that fails is loud.** `Start.run` stops and names the service. Do not wrap it in `pcall`.
- **What belongs to a player ends when they leave.** Empty tables in `Players.PlayerRemoving`.

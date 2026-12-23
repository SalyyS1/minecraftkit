# Saving: nothing lost, nothing doubled

Read this when something should still be there tomorrow, when players lose coins or things, or before an update that changes a save. Limits with their pages stand in `data/platform-rules.json` under `data.`.

## Players lose something: look for the cause first

Go through the table from top to bottom. The first ones are the usual ones. Say which one it is before you repair.

| What is in the code | What happens | How to see it |
|---|---|---|
| **The value is loaded with `or 0`, and nobody asks whether loading worked.** | Roblox does not answer once, the player starts with 0, and this 0 is saved over the real number when they leave | after `pcall`, only the value is used: `coins.Value = value or 0` |
| Saved only in `PlayerRemoving` | A server that closes or crashes takes everything since the last save with it | no `game:BindToClose`, no saving in between |
| The coins are changed on the player's device | The screen shows them, the server never knew them | a `LocalScript` that writes the value |
| Rejoining quickly | The new server reads before the old one has written | it happens only when they come back within seconds |
| Saved under the name | A player with a new name starts from zero | `rbx check` says `save-by-name` |
| Tried only in Studio | Studio does not save unless the switch for it is on | File > Experience Settings > Security, "Enable Studio Access to API Services" ([page](https://create.roblox.com/docs/cloud-services/data-stores), read 23 December 2026). Only in a separate test game, never in the live one |
| The save holds something a store cannot keep: a part, a colour, a table with gaps | The write fails without a word | the red text says "Cannot store" |

`rbx check` names the first two by itself (`failed-load`, `no-last-save`), and the name as a key. It is careful: when the saving goes through several files or modules, it may stay silent. Then read the code that loads and the code that saves.

**The repair is not a patch.** All of these are gone when one file does the saving and nothing else touches the store: `PlayerData`. In a game that was not made with the kit see "Moving an old game over".

**What is already gone** can sometimes be brought back: a data store keeps one older version of an entry for each hour in which it was written, and throws it away 30 days after it was written over ([page](https://create.roblox.com/docs/cloud-services/data-stores/versioning-listing-and-caching), read 23 December 2026). The way: `ListVersionsAsync`, `GetVersionAsync`. Say this to the person before anything new is written. Without looking, promise nothing.

## With the kit

The project made by `rbx new` saves already. `Services/Data.luau` starts it, `Data/Template.luau` says what is kept.

```lua
-- Data/Template.luau: a new field reaches old saves by itself
rod = "willow",

-- in any service
local ok, say = PlayerData.update(player, function(data)
	if data.coins < 30 then
		return false, "You need 30 coins."      -- false: nothing changes
	end
	data.coins -= 30
	data.rod = "ash"
end)
```

- `PlayerData.get(player)` is for reading. It is `nil` while the save opens: then do nothing, never take a start value.
- Take and give in **one** `update`. Two of them can be cut apart.
- The function inside never waits: no `task.wait`, no question to Roblox.
- The device gets its copy by itself: `MyData.get("coins")`, `MyData.watch("coins", function(new, old) end)`.
- When a save cannot be read, the player is sent away with a friendly sentence. That is right: letting them play would write over their things.

## Changing what is kept

| Change | What to do |
|---|---|
| a new field | only `Template.luau` |
| another name or another form | `Template.luau`, and a new step at the end of `Migrations.luau`. Old steps stay as they are |
| a field that nobody needs any more | leave it, or a step that sets it to `nil` |
| the name of the store (`store = "Players"`) | **never** once people play: everybody would start from zero |

Before each update of a released game: play with an old save. `rbx play --only returner` lets somebody leave and come back, on another server, and with a store that fails.

## What not to save

- What follows from something else: the level from the points, a daily task from the date.
- Who owns a pass. Ask with `Passes.owns` each time: trials end, purchases are given back.
- A counter that runs while the player is away. Keep the moment it began (`Growth`).

One table for each player, saved now and then and when they leave. Not at every coin.

## Moving an old game over

For a game with its own `DataStoreService` lines:

1. Keep a copy of the place file.
2. Note the name of the old store, the key (`player.Name`, `player.UserId` ...) and what lies in it.
3. Repair the old lines first when the game is live: load in `pcall`, and when it failed, remember it and **do not save this player**. Save every few minutes and in `game:BindToClose`. This stops the losing today.
4. Then one new store with `PlayerData`. In `PlayerData.onLoaded(function(player, data, isNew) ... end)` a player with `isNew` gets what the old store holds for them, once. Never delete the old store.
5. Test in a second, private game, never in the live one.

When the old key was the name, read the new key first and the old one after it: `store:GetAsync("User_" .. player.UserId) or store:GetAsync(player.Name)`, and write only the new one. Otherwise everybody starts from zero after your repair.

A small example for step 3:

```lua
local loaded: { [Player]: boolean } = {}

local ok, value = pcall(function()
	return store:GetAsync("User_" .. player.UserId)
end)
if ok then
	loaded[player] = true
	coins.Value = value or 0          -- only now does "nothing there" mean a new player
else
	player:Kick("Your coins could not be loaded. Nothing is lost, please join again.")
end
-- when saving:  if loaded[player] then ... end      and every write in a pcall that says when it failed
-- besides in PlayerRemoving also every two minutes and in game:BindToClose
```

## What to tell the person

What the cause was, in one sentence. Whether old coins can come back. How it was tried: "I let a test player leave and come back three times, and once with a store that failed." Real saving on the servers of Roblox was not tried until somebody has done it in the private game: join, collect, leave, wait a minute, join again.

# The first minute

Roblox counts who leaves within 60 seconds and within 180 seconds, and both weigh against a game on the home page ([Discovery](https://create.roblox.com/docs/en-us/discovery), read 23 December 2026). So the first minute is made before the second system of the game.

## What has to be true

| Until second | The new player | Made with |
|---|---|---|
| 0 | sees the name of the game and what is being fetched, not a grey bar | `Loading` |
| 5 | stands in the world, sees one large thing worth walking to, can move | the spawn and the landmark of the world |
| 10 | knows one thing to do: one line of words, one arrow | `Guide` |
| 20 | has pressed or touched something, and it answered with sound, movement and a number | `Effects`, `Sounds`, `Feel` |
| 45 | has the first gain and saw where it went | `UI.hud` with money, `UI.jump` |
| 60 | has seen something he cannot have yet | a door with a level on it, a player with a bigger rod |

And until minute five: no window that opens by itself, no gift of the day, no group, no code, no offer. The windows of the kit refuse it.

## The steps

Three to five steps, each one verb and one place. Write them where the other screens are:

```lua
-- src/ReplicatedStorage/Client/Screens/Start.luau
--!strict
-- The first steps of a new player. The server notes each one, so nobody sees them twice.
local Guide = require("@game/ReplicatedStorage/Kit/Client/Guide")
local UI = require("@game/ReplicatedStorage/Kit/Client/UI")

local Start = {}

function Start.start()
	Guide.start({
		follow = "steps", -- the field of the save that the server module Steps fills
		steps = {
			{ id = "cast", text = "Cast your line", icon = "rod", at = function() return Guide.mark("Zone", "Dock") end },
			{ id = "sell", text = "Sell the fish to Marta", icon = "coin", at = function() return Guide.mark("Npc", "marta") end },
			{ id = "rod", text = "Buy the willow rod", icon = "shop", at = function() return Guide.mark("Shop") end },
		},
		finished = function() UI.toast("Marta knows a deeper place", "gain") end,
	})
end

return Start
```

On the server the service that sees it happen says `Steps.done(player, "cast")`, with the same names as here and in `Steps.start`. The save changes, and the guide goes on by itself. `Guide.mark` finds things by the tags that already lie in the world (`Zone`, `Npc`, `Shop`, `Goal`). The arrow hangs over the place; when the place is out of view it waits at the edge of the screen and points the way. `rbx numbers` shows later at which step people give up.

Rules for steps:

- One verb and one thing: *Cast your line*. Not *Welcome! In this game you can fish.*
- The first step is reached in under ten seconds of walking, in the direction the player already looks.
- Each step gives something. A step that only explains is taken out.
- Never lock the player in place, never hide the way back, never take the camera for more than three seconds.
- Who comes back starts where he was. Nobody sees the start twice.

## Loading without waiting

`Loading` waits for the world and for the save of the player, shows a bar that only moves when something arrived, and lets the player in. It never waits for show: a loading screen of three seconds with pretty pictures costs players. If pictures are still missing after ten seconds, a button lets the player start without them; a missing save is never skipped.

## Try it as a stranger

1. `rbx play` sends a simulated newcomer with a clock through the first minutes. Read when he got his first gain.
2. `rbx screens hud` on the small phone: is there one goal, and nothing else to read?
3. Give the phone to somebody who has never seen the game. Say nothing. Write down the first moment at which his thumb stops.
4. Repair that one moment. Then the next person.

The most frequent reasons for leaving in the first minute, as players and makers name them: they do not know what to do; windows over windows; nothing answers; the buttons lie under the thumb; the picture promised something else.

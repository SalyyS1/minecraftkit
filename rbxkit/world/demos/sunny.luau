--!strict
-- @part world/demos/sunny | finished place: a wishing machine in a green bowl of cliffs, toy houses, a slide, jumps with coins | needs world/World
--
--   lune run world/demos/sunny OUT        writes OUT/World.rbxm, OUT/Terrain.rbxm, OUT/light.json (OUT = gen when missing)
-- One idea: everything leads to the machine that sells wishes. The cliffs close the view, so there is nothing else to look at first.

local process = require("@lune/process")
local World = require("../World")
local w = World.new({ style = "sunny", seed = 11 })

-- a closed green bowl with the machine in its middle: the plan brings the cliffs, the square, the houses and the start
w:compose("plaza", { r = 31, houses = 5, stalls = 2 })

-- left: the slide, and a small wood of another colour behind it
w:put("slide", { x = -76, z = -14, face = { -40, 10 }, high = 20, look = "roof" })
for i, p in { { -92, 26 }, { -78, 40 }, { -90, -44 } } do
	w:put("toy-tree", { x = p[1], z = p[2], leaf = "leaf3", scale = 0.9 + i % 3 * 0.12 })
end
w:put("bench", { x = -64, z = 18, face = { -76, -14 } })
w:mark("Coin", { x = -56, z = 4, Value = 5 })

-- right: the jumping yard, steps in the air up to the goal on the ledge
w:mark("Bounce", { x = 72, z = 14, Power = 80, look = "accent" })
w:mark("Bounce", { x = 84, z = -6, Power = 100, look = "accent2" })
w:put("spinner", { x = 70, z = -34, r = 9, look = "accent" })
for i = 0, 6 do
	local x, z, y = 62 - i * 9.4, -66 - (i % 2) * 7, 3 + i * 2.7
	w:put("platform", { x = x, z = z, y = y, w = 9 - i * 0.3, look = ({ "accent", "roof", "accent2" })[i % 3 + 1], turn = i * 7 - 16 })
	if i % 2 == 1 then
		w:mark("Coin", { x = x, z = z, y = y, Value = 1 })
	end
end
w:mark("Goal", { x = -10, z = -86, face = { 0, 0 }, text = "WISH GRANTED" })

w:eyes(#w.views + 1, "The yard for jumping", 54, 6, { 74, 6, -40 })
w:mood("toy-day")
w:save({ to = process.args[1] or "gen" })

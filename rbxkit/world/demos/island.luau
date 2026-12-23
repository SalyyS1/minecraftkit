--!strict
-- @part world/demos/island | finished place: the harbour Low Tide with lighthouse, docks, a beach and a hill of palms | needs world/World
--
--   lune run world/demos/island OUT
-- One idea: you arrive by sea. The dock leads to a market on planks, a path climbs to the light, the beach is the quiet end.

local process = require("@lune/process")
local World = require("../World")
local w = World.new({ style = "island", seed = 3 })

w:compose("harbour")

-- the quiet end: a beach with a fire, a boat on the sand, a table under palms
local bx, bz = 122, -46
w:level({ x = bx, z = bz, w = 56, d = 44, turn = -20, level = 4.2, soft = 26 })
w:paint({ material = "Sand", x = bx, z = bz, r = 38 })
w:put("campfire", { x = bx, z = bz, seats = 3 })
w:put("table", { x = bx + 15, z = bz - 13, turn = 24, light = true })
w:put("boat", { x = bx - 14, z = bz + 17, beached = true, turn = 128, look = "gold:WoodPlanks" })
w:put("net-rack", { x = bx + 20, z = bz + 4, face = { bx, bz + 30 } })
for i, p in { { 24, -20 }, { 10, -25 }, { -10, -19 }, { 28, -6 } } do
	w:put("palm", { x = bx + p[1], z = bz + p[2], scale = 0.95 + i % 3 * 0.12 })
end
w:put("string-lights", { from = { bx + 11, 15, bz - 25 }, to = { bx + 27, 15, bz - 7 }, sag = 1.6 })
w:put("person", { x = bx - 5, z = bz - 5, face = { bx, bz }, pose = "talk", seed = 5 })

-- rocks in the sea, so that the way in feels narrow; a needle at the edge of the picture
for i, p in { { -52, 66, 2.4 }, { -64, 58, 1.7 }, { 78, 74, 2.2 }, { 88, 66, 1.4 }, { 92, 80, 1 } } do
	w:put("rock", { x = p[1], z = p[2], y = -1.6 - p[3], scale = p[3], seed = i })
end
w:put("rock-spire", { x = -72, z = 74, y = -5, scale = 0.8 })
w:put("duck", { x = 30, z = 20, y = 0 })
w:mark("Zone", { x = 18, z = -6, w = 80, h = 20, d = 24, Name = "Market" })
w:mark("Zone", { x = bx, z = bz, w = 50, h = 20, d = 50, Name = "Quiet Beach" })

w:eyes(#w.views + 1, "At the fire on the beach", bx + 11, bz + 8, { -30, 24, -8 })
w:mood("golden")
w:save({ to = process.args[1] or "gen" })

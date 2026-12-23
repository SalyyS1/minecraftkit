--!strict
-- @part world/demos/orbit | finished place: the round heart of a station with an old tree under a ring of light | needs world/World
--
--   lune run world/demos/orbit OUT
-- One idea: the only green thing out here stands in the middle, and everybody works around it.

local process = require("@lune/process")
local World = require("../World")
local w = World.new({ style = "orbit", seed = 4 })

w:compose("orbit-garden")
for _, zone in { { "Garden", 0, 0, 60, 60 }, { "Workshop", 57, -18, 14, 14 }, { "Green room", -57, -18, 14, 14 } } do
	w:mark("Zone", { x = zone[2], z = zone[3], y = 10, w = zone[4], h = 20, d = zone[5], Name = zone[1] })
end
w:mood("orbit-night")
w:save({ to = process.args[1] or "gen" })

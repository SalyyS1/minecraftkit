--!strict
-- @part world/demos/orbit | finished place: a white station around its reactor, with greenhouse, hangar and bridge | needs world/World
--
--   lune run world/demos/orbit OUT
-- One idea: every corridor points at the light of the core. Orange shows where one can go, teal where the station lives.

local process = require("@lune/process")
local World = require("../World")
local w = World.new({ style = "orbit", seed = 4 })

w:compose("station-ring")
for _, zone in { { "Core", 0, 0, 60, 60 }, { "Hangar", 95, 0, 54, 46 }, { "Greenhouse", -93, 0, 44, 40 }, { "Bridge", 0, -88, 44, 30 } } do
	w:mark("Zone", { x = zone[2], z = zone[3], y = 8, w = zone[4], h = 16, d = zone[5], Name = zone[1] })
end
w:mood("orbit-night")
w:save({ to = process.args[1] or "gen" })

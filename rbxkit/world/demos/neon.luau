--!strict
-- @part world/demos/neon | finished place: a wet square before the gate of a night market | needs world/World
--
--   lune run world/demos/neon OUT
-- One idea: warm rooms in a violet night. Pink is the gate, blue is the arcade, everything else that shines is somebody's shop.

local process = require("@lune/process")
local World = require("../World")
local w = World.new({ style = "neon", seed = 21 })

w:compose("night-lane")
w:mark("Zone", { x = 0, z = -35, w = 26, h = 24, d = 130, Name = "Night market" })
w:mood("neon-night")
w:save({ to = process.args[1] or "gen" })

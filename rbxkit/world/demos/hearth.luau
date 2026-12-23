--!strict
-- @part world/demos/hearth | finished place: a market square below the castle of a giant stone knight | needs world/World
--
--   lune run world/demos/hearth OUT
-- One idea: the road. It leads from the visitor over the square, past bread and lanterns, up to the one who stands on the hill.

local process = require("@lune/process")
local World = require("../World")
local w = World.new({ style = "hearth", seed = 8 })

w:compose("keep-square")
w:mood("village-afternoon")
w:save({ to = process.args[1] or "gen" })

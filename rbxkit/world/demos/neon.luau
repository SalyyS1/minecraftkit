--!strict
-- @part world/demos/neon | finished place: a crossing in a city at night after rain, noodles, cars, the sign tower | needs world/World
--
--   lune run world/demos/neon OUT
-- One idea: two colours of light and one warm one. Pink and blue belong to signs, amber to rooms where people are.

local process = require("@lune/process")
local World = require("../World")
local w = World.new({ style = "neon", seed = 21 })

w:compose("city-corner")

-- things that hang over the street, and a board that tells what tonight is about
w:put("billboard", { x = -17.2, z = -43.4, face = { 4, 30 }, text = "ROOFTOP RUN 1:10", look = "accent2", high = 16.2, w = 18, h = 8 })
w:put("neon-sign", { x = 24.2, z = 62, y = 30, turn = -90, text = "MOTH HOTEL", w = 16, h = 4.4, look = "glow2" })
w:put("trash", { x = 21, z = 66 })
w:put("person", { x = 20, z = 74, face = { 0, 60 }, pose = "wave", hair = "spikes", seed = 9 })
w:mark("Zone", { x = 0, z = -10, w = 60, h = 40, d = 60, Name = "Crossing" })
w:mood("neon-night")
w:save({ to = process.args[1] or "gen" })

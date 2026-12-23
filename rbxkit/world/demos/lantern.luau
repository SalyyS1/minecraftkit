--!strict
-- @part world/demos/lantern | finished place: a camp in a deep wood by night, a lake, a cabin, a ruin, the tree full of lanterns | needs world/World
--
--   lune run world/demos/lantern OUT
-- One idea: warm means safe. Every warm light stands where players may rest; the blue between them belongs to the wood.

local process = require("@lune/process")
local World = require("../World")
local w = World.new({ style = "lantern", seed = 5 })

w:compose("camp", { tents = 3 })

w:put("ruin", { x = -58, z = 58, face = { -10, 60 }, glow = true })
w:put("sky-lanterns", { x = 6, z = -60, n = 9, r = 46, low = 60, high = 120 })
w:put("string-lights", { from = { 2, 17, -24 }, to = { -24, 15, -12 }, sag = 3, off = true })
w:put("sign", { x = 21, z = 74, face = { 11, 96 }, text = "NO FIRE, NO SLEEP", w = 9, h = 2.6 })
w:mark("Zone", { x = 0, z = 0, w = 60, h = 24, d = 60, Name = "Camp" })
w:eyes(#w.views + 1, "In the ruin", -46, 70, { -62, 8, 50 })
w:mood("lantern-night")
w:save({ to = process.args[1] or "gen" })

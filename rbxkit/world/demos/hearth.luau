--!strict
-- @part world/demos/hearth | finished place: a town wall, a timber village around a green, a keep on the hill | needs world/World
--
--   lune run world/demos/hearth OUT
-- One idea: the way upwards. Between the towers to the green, and from there up to the keep.

local process = require("@lune/process")
local World = require("../World")
local w = World.new({ style = "hearth", seed = 8 })

w:compose("village", { houses = 7 })

-- the town wall closes the street on both sides of the way in; between its towers one sees the keep
w:put("tower", { x = -20, z = 74, high = 13, wide = 10, door = false })
w:put("tower", { x = 30, z = 72, high = 13, wide = 10, door = false })
w:put("castle-wall", { points = { { -26, 74 }, { -58, 68 }, { -92, 48 } }, high = 10 })
w:put("castle-wall", { points = { { 36, 72 }, { 66, 64 }, { 98, 42 } }, high = 10 })
w:put("banner", { x = -13.5, z = 78, face = { 6, 118 } })
w:put("banner", { x = 23, z = 77, face = { 6, 118 } })
w:put("windmill", { x = 92, z = -78, face = { 0, 20 } })
w:put("sign", { x = 21, z = 101, face = { 8, 122 }, text = "EMBER HOLLOW", high = 3 })
w:put("cart", { x = -17, z = 98, turn = 60 })

w:mood("village-afternoon")
w:save({ to = process.args[1] or "gen" })

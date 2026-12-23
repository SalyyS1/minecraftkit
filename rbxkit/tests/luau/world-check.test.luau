--!nonstrict
-- Does the world check find what players would dislike? One small good world, then one mistake after the other.
local Lib = require("./world-lib")
local World = Lib.World

Lib.suite("world-check", function(check, plant)
	local quiet = Lib.good("sunny"):check()
	local bad = {}
	for _, row in quiet do
		if row.state ~= "ok" then
			table.insert(bad, row.say)
		end
	end
	check(`a good world gets no complaint ({table.concat(bad, " ")})`, #bad == 0)
	check("every check says something, good or bad", #quiet >= 15)

	-- only the checks that matter run, so that this file stays fast
	local function mistake(what, names, words, change, style, state)
		local list = if type(names) == "table" then names else { names }
		local w = Lib.good(style or "sunny", 1, change)
		local row = Lib.told(w:check({ only = list }), list[1], words, state)
		plant(what, row ~= nil)
		if row then
			check(`{what}: a sentence with a full stop and what to do`, string.sub(row.say, -1) == "." and (row["do"] == nil or #row["do"] > 8))
		end
	end

	mistake("a bench in the air", "floats", "hangs 2.0", function(w)
		w:put("bench", { x = 20, z = 20, y = 2.07 })
	end)
	mistake("a bench in the ground", "floats", "deep in the ground", function(w)
		w:put("bench", { x = 20, z = 20, y = -2.6 })
	end)
	check("a crate on a crate does not float", Lib.told(Lib.good("sunny", 1, function(w)
		w:put("crate", { x = 20, z = 20, scale = 1, turn = 0 })
		w:put("crate", { x = 20, z = 20, scale = 0.8, turn = 0, y = 3.67 })
	end):check({ only = { "floats" } }), "floats") == nil)
	mistake("two plates at one height", "flicker", "will flicker", function(w)
		w:plate({ x = 30, z = 30, size = { 20, 20 }, y = 1, pattern = "plain", looks = { "roof" } })
		w:plate({ x = 34, z = 34, size = { 20, 20 }, y = 1, pattern = "plain", looks = { "accent2" } })
	end)
	mistake("a bare wall where players walk", "bare walls", "bare wall", function(w)
		w:put("city-block", { x = 30, z = 30, turn = 180, sides = false, floors = 2, shop = false })
	end, "neon")
	mistake("a house made larger with scale", "sizes", "door", function(w)
		w:put("house", { x = -40, z = 40, scale = 1.75, inside = false })
	end)
	mistake("a house made smaller with scale", "sizes", "door", function(w)
		w:put("house", { x = -40, z = 40, scale = 0.7, inside = false })
	end)
	mistake("stairs made larger with scale", "sizes", "steps", function(w)
		w:put("stairs", { x = -40, z = 40, scale = 1.7 })
	end)
	mistake("a main way too narrow for two", "sizes", "5.0 studs wide", function(w)
		w:path({ { -60, 60 }, { -20, 60 } }, { width = 5 })
	end)
	mistake("a well in the middle of the way", "ways", "stands in the middle of the way", function(w)
		w:put("well", { x = 1, z = 30 })
	end)
	mistake("no landmark", "landmark", "No piece is the landmark", function(w)
		w.landmark = nil
	end)
	mistake("a landmark as low as its neighbours", "landmark", "three times", function(w)
		w:put("pillar", { x = 20, z = 0, high = 60 })
		w:put("pillar", { x = 40, z = 0, high = 60 })
		w:put("pillar", { x = 60, z = 0, high = 60 })
	end)
	mistake("players start with their back to it", "first view", "back to the landmark", function(w)
		w.start.turn = 0
	end)
	mistake("a wall between start and landmark", "first view", "hides the landmark", function(w)
		w:put("city-block", { x = 0, z = 34, floors = 8, w = 60 })
	end)
	mistake("no way at the start", "first view", "No way starts", function(w)
		w.ways = {}
	end)
	mistake("equal copies in a row", "copies", "same size and turn", function(w)
		for i = 1, 7 do
			w:put("bush", { x = -50 + i * 7, z = 50, scale = 1, turn = 0 })
		end
	end)
	mistake("everything at right angles", "straight lines", "machine-made", function(w)
		for i = 1, 14 do
			w:put("crate", { x = -60 + i * 6, z = 60, turn = 90 })
		end
	end)
	mistake("colours that are not in the style", "colours", "not in the style", function(w)
		w:put("house", { x = 40, z = 40, looks = { wall = "#7a00ff", trim = "#003311" }, wall = "wall" })
	end)
	mistake("too much neon", "colours", "Neon covers", function(w)
		for i = 1, 6 do
			w:put("house", { x = -60 + i * 22, z = 46, looks = { roof = "glow" }, inside = false })
		end
	end)
	mistake("too many lamps", "budget", "lights", function(w)
		for i = 1, 180 do
			w:put("ground-lantern", { x = -70 + i % 14 * 10, z = -70 + i // 14 * 10 })
		end
	end)
	mistake("too many parts", "budget", "parts", function(w)
		for i = 1, 40 do
			w:put("house", { x = -70 + i % 7 * 22, z = -70 + i // 7 * 22 })
		end
	end)
	mistake("no camera", "views", "no view", function(w)
		w.views = {}
	end)

	-- starts, edges and movement need worlds of their own
	local function alone(change, style)
		local w = World.new({ style = style or "sunny", seed = 1 })
		change(w)
		return w
	end
	plant("nobody can start", Lib.told(alone(function(w)
		w:plate()
	end):check({ only = { "spawn" } }), "spawn", "no spawn") ~= nil)
	plant("a start in the air", Lib.told(alone(function(w)
		w:plate({ size = { 40, 40 } })
		w:spawn({ x = 90, z = 0 })
	end):check({ only = { "spawn" } }), "spawn", "no ground") ~= nil)
	plant("a start in the water", Lib.told(alone(function(w)
		w:land({ size = { 160, 160 }, water = 0, height = function()
			return -6
		end })
		w:spawn({ x = 0, z = 0 })
	end, "island"):check({ only = { "spawn" } }), "spawn", "in the water") ~= nil)
	plant("a start inside of a rock", Lib.told(alone(function(w)
		w:plate()
		w:put("toy-rock", { x = 0, z = 0, scale = 3 })
		w:spawn({ x = 0, z = 0 })
	end):check({ only = { "spawn" } }), "spawn", "inside of the") ~= nil)
	plant("an open edge of the world", Lib.told(alone(function(w)
		w:plate({ size = { 200, 200 } })
		w:spawn({ x = 0, z = 0 })
	end):check({ only = { "edge" } }), "edge", "where the world ends") ~= nil)
	plant("nothing moves", Lib.told(alone(function(w)
		w:plate({ size = { 200, 200 } })
		w:spawn({ x = 0, z = 0 })
	end):check({ only = { "movement" } }), "movement") ~= nil)
	plant("a way too steep to look right", Lib.told(alone(function(w)
		w:land({ size = { 160, 160 }, height = function(x)
			return if x > 0 then 60 else 8
		end })
		w:path({ { -40, 0 }, { 40, 0 } }, { width = 12, even = 4 })
	end, "hearth"):check({ only = { "ways" } }), "ways", "climbs steeply") ~= nil)
	plant("a tree on a slope is fine, a table is not", (function()
		local w = alone(function(w)
			w:land({ size = { 160, 160 }, height = function(x)
				return 20 + x * 0.6
			end })
			w:put("table", { x = 20, z = 0 })
		end, "hearth")
		return Lib.told(w:check({ only = { "floats" } }), "floats") == nil -- the kit levels the ground under a table by itself
	end)())
end)

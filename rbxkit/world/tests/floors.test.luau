--!nonstrict
-- Ground and shapes that are reckoned when a world is saved: the lawn of triangles, the paving, wet ground, tiled roofs, the ring of station walls.
local Lib = require("../../tests/luau/world-lib")
local World = Lib.World
local Paving = require("../base/paving") :: any

local function count(root, name)
	local n = 0
	for _, part in root:GetDescendants() do
		if part:IsA("BasePart") and (not name or part.Name == name) then
			n += 1
		end
	end
	return n
end

Lib.suite("world-floors", function(check)
	-- a lawn of triangles follows the land it was made from
	local w = World.new({ style = "hearth", seed = 5 })
	w:land({ size = { 260, 260 }, base = 8, facets = true, shapes = { { "hills", high = 2 }, { "hill", x = -50, z = -50, r = 40, high = 14 } } })
	w:path({ { 0, 110 }, { 6, 40 }, { 0, 0 } }, { width = 12 })
	w:pave({ x = 0, z = -12, w = 50, d = 40, round = 8 })
	w:put("gable-house", { x = 48, z = 10, face = { 0, 0 } })
	w:mark("Coin", { x = 0, z = 60 })
	w:spawn({ x = 0, z = 100, turn = 180 })
	w:check()
	local worst, where = 0, ""
	for x = -100, 100, 11 do
		for z = -100, 100, 11 do
			if not w:paved_at(x, z) then
				local miss = math.abs(w:height(x, z) - (w.ground:height(x, z) - w.ground.sunk(x, z)))
				if math.sqrt(x * x + z * z) < 88 and miss > worst then
					worst, where = miss, `{x}, {z}`
				end
			end
		end
	end
	check(string.format("the lawn lies at most a stud and a half beside the land it is made from: %.2f at %s", worst, where), worst < 1.5)
	local lawn = count(w.root, "Lawn")
	check(`a lawn of 260 studs costs few parts: {lawn}`, lawn > 100 and lawn < 900)
	check("water and caves need terrain, and it says so", not pcall(function()
		World.new({ style = "hearth", seed = 1 }):land({ facets = true, water = 2 })
	end))

	-- the paving: stones on the floor and nowhere else, and the walking height is theirs
	local stones, outside, area = 0, 0, 0
	for _, part in w.root:GetDescendants() do
		if part:IsA("BasePart") and part.Name == "Stone" and part.Parent.Name == "Paving" then
			stones += 1
			area += part.Size.X * part.Size.Z
			local p = part.CFrame.Position
			outside += if Paving.edge(w, p.X, p.Z) > 0.5 then 1 else 0
		end
	end
	local floor = 0
	for x = -40, 40 do
		for z = -40, 120 do
			floor += if Paving.edge(w, x, z) < 0 then 1 else 0
		end
	end
	check(`{stones} stones, none beside the floor`, stones > 60 and outside == 0)
	check(string.format("the stones fill the floor: %.2f of it", area / floor), area / floor > 0.8 and area / floor < 1.75) -- a stone fills about three quarters of its box
	check("somebody on the paving stands higher than somebody on the lawn beside it", w:height(0, 60) > w:height(12, 60) + 0.2)
	check("the kerb runs around the whole floor", count(w.root, "Kerb") > 40)
	local again = World.new({ style = "hearth", seed = 5 })
	again:land({ size = { 260, 260 }, base = 8, facets = true })
	again:pave({ x = 0, z = 0, r = 20 })
	again:check()
	check("a round place is paved too", count(again.root, "Stone") > 20)

	-- wet ground: shine under the stones, for what stands beside it
	local n = World.new({ style = "neon", seed = 3 })
	n:wet({ x = 0, z = 0, w = 26, d = 80 })
	n:put("city-block", { x = -25.4, z = 0, turn = 90, kind = "noodles" })
	n:check()
	check("wet ground shows the shine of a shop", count(n.root, "Shine") >= 6)
	check("one can stand on it", n:height(0, 0) == 0)

	-- the cheap house for the distance
	local h = World.new({ style = "hearth", seed = 4 })
	h:plate({ size = { 200, 200 }, pattern = "plain" })
	local near, far = count(h:put("gable-house", { x = -40, z = 0 })), count(h:put("gable-house", { x = 40, z = 0, far = true }))
	check(`far = true costs a third or less: {far} of {near} parts`, far * 3 <= near)

	-- wall parts of a station close a circle
	local o = World.new({ style = "orbit", seed = 4 })
	o:plate({ size = { 160, 160 }, pattern = "plain" })
	local r, wide = 40, 2 * 40 * math.tan(math.pi / 16)
	for i = 0, 15 do
		local a = i * 2 * math.pi / 16
		o:put(({ "shell-wall", "shell-window", "shell-door", "shell-bay" })[i % 4 + 1], { x = math.sin(a) * r, z = math.cos(a) * r, y = 0, turn = math.deg(a) + 180, w = wide })
	end
	local bad = {}
	for _, row in o:check() do
		if row.name == "flicker" and row.state == "bad" then
			table.insert(bad, row.say)
		end
	end
	check(`sixteen wall parts make a ring without flicker {table.concat(bad, " ")}`, #bad == 0)
end)

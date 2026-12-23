--!nonstrict
-- The sums under the world kit: chance, shapes, the bytes of terrain, light moods, style files.
local fs, serde, roblox = require("@lune/fs"), require("@lune/serde"), require("@lune/roblox")
local Lib = require("./world-lib")
local World = Lib.World
local Random = require("../../world/base/random")
local Shape = require("../../world/base/shape")
local Terrain = require("../../world/base/terrain")
local Land = require("../../world/base/land")
local Mood = require("../../world/base/mood")
local STYLES = { "sunny", "island", "hearth", "lantern", "neon", "orbit" }

Lib.suite("world-base", function(check)
	-- chance: equal for one seed, even over its range, and a fork does not depend on what was drawn elsewhere
	local a, b, c = Random.new(7), Random.new(7), Random.new(8)
	local same, other, sum, low, high = true, 0, 0, 1, 0
	for _ = 1, 4000 do
		local x, y, z = a:number(), b:number(), c:number()
		same = same and x == y
		other += if x == z then 1 else 0
		sum += x
		low, high = math.min(low, x), math.max(high, x)
	end
	check("one seed gives one row of numbers, another seed another", same and other < 5)
	check("numbers are spread evenly", math.abs(sum / 4000 - 0.5) < 0.02 and low >= 0 and low < 0.01 and high < 1 and high > 0.99)
	local r1, r2 = Random.new(3), Random.new(3)
	check("a fork is found by its name and place", r1:fork("house", 27, -12):number() == r2:fork("house", 27, -12):number() and r1:fork("house", 27, -12):number() ~= r1:fork("house", 28, -12):number())
	local seen = {}
	for _ = 1, 300 do
		seen[r1:whole(1, 6)] = true
	end
	check("whole numbers reach both ends", seen[1] and seen[6] and not seen[0] and not seen[7])

	-- shapes
	local way = Shape.way({ { 0, 0 }, { 0, 40 }, { 30, 40 } })
	local d, along = way:distance(10, 20)
	check("distance to a way and how far along it", d == 10 and along == 20 and way.long == 70)
	local x, z, turn = way:at(55)
	check("a place on a way and its direction", x == 15 and z == 40 and math.abs(turn - 90) < 1e-9)
	check("a piece at 0,0 that looks at +z has turn 0, at +x 90", Shape.facing(0, 0, 0, 9) == 0 and Shape.facing(0, 0, 9, 0) == 90)
	check("distance to a turned rectangle", Shape.toRect(0, 12, 0, 0, 5, 10, 0) == 2 and math.abs(Shape.toRect(0, 12, 0, 0, 5, 10, 90) - 7) < 1e-9 and Shape.toRect(1, 1, 0, 0, 5, 10, 33) < 0)
	local curve = Shape.curve({ { 0, 0 }, { 40, 10 }, { 80, 0 } }, 8)
	check("a curve goes through its first and last point", curve[1][1] == 0 and curve[#curve][1] == 80 and #curve > 6)

	-- terrain: what is written comes back, and the ground lies where it was asked for
	local function height(px, pz)
		return 9 + 4 * math.sin(px / 20) + 3 * math.cos(pz / 16)
	end
	local blob, used = Terrain.encode({ lo = { -64, -16, -64 }, hi = { 64, 32, 64 }, water = 4, column = function(px, pz)
		return height(px, pz), "Grass", "Ground"
	end })
	local top, cells, wet = {}, 0, 0
	Terrain.decode(blob, function(cx, cy, cz, material, solid)
		cells += 1
		if material == "Water" then
			wet += 1
		elseif solid > 0 then
			local key = cx .. ":" .. cz
			top[key] = math.max(top[key] or -1e9, (cy + 0.5 + solid) * 4)
		end
	end)
	local worst = 0
	for cx = -16, 15 do
		for cz = -16, 15 do
			worst = math.max(worst, math.abs((top[cx .. ":" .. cz] or 1e9) - height((cx + 0.5) * 4, (cz + 0.5) * 4)))
		end
	end
	local total = 0
	for _, amount in used do
		total += amount
	end
	check(`the ground is written to {string.format("%.3f", worst)} studs`, worst < 0.07)
	check("every written cell is read again", cells == total and (used.Water or 0) == wet)
	local wide = { size = { 200, 200 }, water = 0, sea = 500, shapes = { { "hills" }, { "island", r = 80 } } }
	local style = World.new({ style = "island" }).style.terrain
	local one, count = Land.new(wide, style, 3):encode()
	local sea = 0
	Terrain.decode(one, function(cx, _, _, material)
		sea += if material == "Water" and cx >= 60 then 1 else 0
	end)
	local again = 0
	Terrain.decode(one, function()
		again += 1
	end)
	local all = 0
	for _, amount in count do
		all += amount
	end
	check("the open sea is there and counted right", sea > 1000 and again == all)
	for _, shape in { "hills", "hill", "mountain", "plateau", "island", "ring", "valley", "river", "pond", "terrace", "cave" } do
		local spec = { shape, r = 40, high = 20, level = 12, points = { { -60, 0 }, { 60, 10 } }, from = { -20, 4, 0 }, to = { 20, 6, 0 } }
		local ok, land = pcall(Land.new, { size = { 160, 160 }, water = 2, shapes = { { "hills" }, spec } }, style, 5)
		local h = ok and land:height(3, 5)
		check(`the shape "{shape}" gives a height`, ok and h == h and math.abs(h) < 200 and #land:encode() > 100)
	end
	local ok, problem = pcall(Land.new, { shapes = { { "volcano" } } }, style, 1)
	check("a wrong shape is one sentence with the right names", not ok and string.find(tostring(problem), "There are: cave, hill", 1, true) ~= nil)

	-- a pad is level, a way has no steps
	local land = Land.new({ size = { 300, 300 }, shapes = { { "hills", high = 9, wide = 40 } } }, style, 4)
	local level = land:pad(20, 20, 12, 9, 30)
	check("a pad is level under a turned house", math.abs(land:height(20, 20) - level) < 1e-6 and math.abs(land:height(26, 24) - level) < 1e-6)
	land:way({ { -100, -60 }, { -40, -50 }, { 0, -70 } }, 12, {})
	local step, before = 0, nil
	local walked = Shape.way({ { -100, -60 }, { -40, -50 }, { 0, -70 } })
	for s = 0, walked.long, 2 do
		local px, pz = walked:at(s)
		local h = land:height(px, pz)
		step = math.max(step, if before then math.abs(h - before) / 2 else 0)
		before = h
	end
	check(`a way through hills rises softly ({string.format("%.2f", step)})`, step < 0.45)

	-- moods: complete, in range, and none looks like the light of an empty place
	local moods = serde.decode("json", fs.readFile("data/moods.json")).moods
	local TEMPLATE = { Ambient = { 70, 70, 70 }, OutdoorAmbient = { 70, 70, 70 }, Brightness = 3, ColorShift_Top = { 0, 0, 0 }, EnvironmentDiffuseScale = 1, ExposureCompensation = 0, ShadowSoftness = 0.2, ClockTime = 14.5 }
	local AIR = { Density = 0.3, Offset = 0.25, Color = { 199, 199, 199 }, Decay = { 106, 112, 125 }, Glare = 0, Haze = 0 }
	local many, faults = 0, {}
	for id, mood in moods do
		many += 1
		local near = 0
		for key, value in TEMPLATE do
			near += if serde.encode("json", mood.Lighting[key]) == serde.encode("json", value) then 1 else 0
		end
		for key, value in AIR do
			near += if serde.encode("json", mood.Atmosphere[key]) == serde.encode("json", value) then 1 else 0
		end
		if near > 4 then
			table.insert(faults, `{id} has {near} values of the empty place`)
		end
		for _, part in { "Lighting", "Atmosphere", "Sky", "Bloom", "Color", "SunRays", "Clouds" } do
			if type(mood[part]) ~= "table" then
				table.insert(faults, `{id} has no {part}`)
			end
		end
		if #mood.say < 20 or #mood.use < 8 or #mood.styles == 0 or mood.inside == nil then
			table.insert(faults, `{id} does not say what it is for`)
		end
		-- a value the engine does not know would be lost without a word, so every one is set on a real object
		local node = Mood.node(mood, id)
		local function fill(tree)
			local item = roblox.Instance.new(tree["$className"])
			for key, value in tree["$properties"] do
				local set = if type(value) == "table" then roblox.Color3.new(value[1], value[2], value[3]) elseif key == "LightingStyle" then roblox.Enum.LightingStyle[value] else value
				if not pcall(function()
					item[key] = set
				end) then
					table.insert(faults, `{id}: {tree["$className"]}.{key} cannot be set`)
				end
			end
			for key, child in tree do
				if string.sub(key, 1, 1) ~= "$" then
					fill(child)
				end
			end
		end
		fill(node.Lighting)
	end
	check(`{many} moods, all complete: {table.concat(faults, "; ")}`, many >= 24 and #faults == 0)
	check("the hour is written the way a place file keeps it", Mood.node(moods["blue-hour"], "x").Lighting["$properties"].TimeOfDay == "19:12:00")

	-- styles: every name they use exists
	local known, names = {}, {}
	for _, piece in World.pieces() do
		known[piece.id] = true
	end
	for _, id in STYLES do
		local w = World.new({ style = id })
		for name, own in w.style.pieces do
			for _, target in if type(own) == "table" and #own > 0 then own else { own } do
				local real = if type(target) == "table" then target.is or name else target
				if not known[real] and w.style.pieces[real] == nil then
					table.insert(names, `{id}: {name} is "{real}"`)
				end
			end
		end
		for _, mood in w.style.moods do
			if not moods[mood] then
				table.insert(names, `{id}: mood {mood}`)
			end
		end
	end
	check(`the six styles only name pieces and moods that exist: {table.concat(names, "; ")}`, #names == 0)
	local wrong, text = pcall(function()
		World.new({ style = "sunny" }):put("hous", { x = 0, z = 0 })
	end)
	check("a misspelt piece is answered with the right one", not wrong and string.find(tostring(text), "house", 1, true) ~= nil)
	check("the measures can be read", serde.decode("json", fs.readFile("data/measures.json")).body.jump_height == 7.2)
end)

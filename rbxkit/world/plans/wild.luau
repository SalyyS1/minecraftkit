--!strict
-- @part world/plans/wild | places outside of towns: harbour, camp in a clearing, farm | needs world/plans/frame, world/plans/town
--
--   w:compose("harbour")                     -- needs the sea: alone it makes its own coast
--   w:compose("camp", { tents = 4, lake = true })
--   w:compose("farm", { x = 120, z = -40, turn = -30 })

local Frame = require("./frame")
local Town = require("./town")

local Wild: { [string]: any } = {}
local cluster, group = Town.cluster.make, Town.group.make

local COMMON = { spawn = "false: no start here", views = "false: no cameras", backdrop = "false: no horizon", landmark = "id of the piece that stands highest" }
local function options(more: { [string]: string }): { [string]: string }
	local all = table.clone(COMMON)
	for key, value in more do
		all[key] = value
	end
	return all
end

-- ----------------------------------------------------------------------------------------------- harbour

Wild.harbour = {
	say = "A small harbour: players arrive on the head of a long dock and see the quay with its houses and the lighthouse on the cliff.", size = { 260, 80, 250 },
	options = options({ houses = "how many houses at the quay (4)", inside = "false: no furnished houses (cheaper)" }),
	make = function(w: any, o: any)
		local f = Frame.new(w, o, 130)
		-- the coast runs along x: land behind it (-z), sea in front; a cliff on the left carries the landmark
		f:base({
			sea = true, coast = true, level = 7,
			height = function(wx: any, wz: any)
				local dx, dz = wx - f.x, wz - f.z
				local x, z = dx * f.c - dz * f.s, dx * f.s + dz * f.c
				local Shape = Frame.shape
				local line = 10 + 12 * Shape.noise(x, 3, 60, 4) + 9 * Shape.noise(x, 9, 24, 7) - 34 * Shape.smooth(70, 130, math.abs(x + 6)) * (if x > 0 then 1 else -0.5)
				local d = z - line -- studs out into the sea
				local land = 6.4 + 7 * Shape.smooth(-30, -100, d) + 2.6 * Shape.rough(x, z, 60, 5)
				return land + (-15 - land) * Shape.smooth(-9, 34, d)
			end,
			shapes = {
				{ "plateau", x = -88, z = -26, r = 32, rz = 30, level = 14, edge = 11 },
				{ "hill", x = 62, z = -122, r = 54, high = 24, steep = 0.4 },
				{ "hill", x = -20, z = -132, r = 70, high = 26, steep = 0.3 },
			},
		})
		if not w.ground then
			error('The plan "harbour" needs terrain with water. Call w:land{ water = 0, ... } first, or start with an empty world.', 0)
		end
		local list = f.random:shuffle(w.style.names)
		f:put(o.landmark or "lighthouse", -88, -26, { landmark = true, high = if o.landmark then nil else 40, face = { -30, 20 } })
		f:open({ 4, 82 }, { -88, -26 })
		-- the quay: a strip of planks behind a stone edge
		local quay = f:level(8, -8, 92, 22, 10)
		local wx, wz = f:at(8, -6)
		w:plate({ x = wx, z = wz, turn = f.turn + 90, y = quay + 0.35, size = { 17, 88 }, pattern = "planks", looks = { "plank", "plank", "wood" }, name = "Quay" })
		-- docks
		local sea = w.ground.water or 0
		f:put("dock", 0, 0, { from = { 4, 3.1 }, to = { 4, 74 }, wide = 10, head = 24, high = quay + 0.3 - sea })
		f:put("dock", 0, 0, { from = { 44, 3.1 }, to = { 48, 40 }, wide = 7.4, high = quay + 0.3 - sea, lamps = false })
		f:put("sailboat", -13, 46, { turn = 186 })
		f:put("sailboat", 60, 26, { turn = 172, look = "accent:WoodPlanks", sail = false })
		f:put("boat", 17, 34, { turn = 80 })
		f:put("boat", 38.4, 30, { turn = 8, look = "gold:WoodPlanks" })
		f:put("boat", -31, 6, { beached = true, turn = 40 })
		f:put("buoy", -30, 78, {})
		f:put("buoy", 34, 92, {})
		-- houses look over the water, each a bit further back
		local n = o.houses or 4
		for i = 1, n do
			local x = -30 + (i - 1) * 32
			f:put(if i % 2 == 0 then "shop" else "house", x, -45 - (i % 3) * 5, { face = { x * 0.86, 10 }, text = if i % 2 == 0 then list[(i // 2) % #list + 1] else nil, inside = if o.inside == false or i > 2 then false else nil, goods = "fish" })
		end
		f:path({ { 4, -12 }, { 3, -20 }, { -22, -24 }, { -44, -26 }, { -58, -42 }, { -76, -40 } }, { width = 11 })
		f:path({ { 6, -20 }, { 40, -24 }, { 78, -26 }, { 98, -44 } }, { width = 9 })
		f:path({ { 17, -22 }, { 18, -54 }, { 4, -80 } }, { width = 8, main = false })
		-- the market on the planks: groups with room between them
		f:put("stall", 25, -9, { face = { 14, 10 }, goods = "fish", text = list[5 % #list + 1] })
		f:put("fish-crates", 13, -4, {})
		f:put("fish-crates", 35, -3, {})
		f:put("net-rack", -34, -8, { face = { -28, 20 } })
		f:put("net-rack", 57, -9, { face = { 50, 20 } })
		cluster(f, -14, -11, { 0, 10 })
		cluster(f, 43, -7, { 40, 6 })
		f:put("barrel", 11.6, 1, {})
		f:put("bench", -24, -4, { face = { -20, 40 } })
		f:put("signpost", 13, -11, { to = { { list[1], f:at(-88, -26) }, { list[2], f:at(98, -44) } } })
		for i, p in { { -20, -16 }, { 34, -16 }, { 66, -17 }, { -42, -18 }, { 23, -40 } } do
			f:put("lamp", p[1], p[2], { turn = i * 70 })
		end
		group(f, 1, -9, 3)
		f:put("person", 6.6, 58, { face = { 5, 100 }, pose = "wave", hat = "straw" })
		f:put("person", -6.4, 77, { face = { -40, 66 }, item = "rod", pose = "hold" }) -- on the head of the dock, out of the first picture
		f:put("person", 24.4, -13.6, { face = { 20, 6 }, job = "apron", pose = "hips" })
		f:put("duck", -10, 24, { y = sea })
		f:put("duck", -13, 27, { y = sea, young = true })
		f:put("birds", 30, 40, { y = 0, high = 46, n = 5 })
		f:scatter({ "tree", "tree", "bush" }, { count = 24, w = 240, d = 130, x = 0, z = -100, gap = 17, groups = 9, ways = 10, low = sea + 4 })
		f:scatter({ "bush", "rock", "bush" }, { count = 18, w = 240, d = 120, x = 0, z = -60, gap = 7, groups = 8, low = sea + 3, slope = 0.9 })
		f:scatter("rock", { count = 16, w = 230, d = 44, x = 0, z = 14, gap = 8, low = sea - 3, slope = 1.4, within = function(x: any)
			return x < -44 or x > 78
		end })
		f:scatter("grass", { count = 20, w = 220, d = 110, x = 0, z = -66, gap = 4, groups = 8, low = sea + 3, ways = 2, tall = false })
		return f:finish({
			spawn = { 4, 82 }, goal = { -34, 26, -30 }, y = quay + 0.3, aside = 4,
			views = { { "On the quay", -6, -2, { 50, 6, -20 } }, { "From the cliff", -66, -26, { 30, 4, 14 } }, { "The second dock", 47, 34, { -20, 14, -22 } } },
			above = { { 118, 78, 132 }, { 0, 0, -10 } },
		})
	end,
}

-- ----------------------------------------------------------------------------------------------- camp in a clearing

Wild.camp = {
	say = "A clearing with a fire, tents and logs, closed by tall trees; lanterns lead to it, and the landmark stands behind the fire.", size = { 220, 90, 220 },
	options = options({ tents = "how many tents (3)", cabin = "false: no cabin", lake = "true: a lake with a dock at the side", mist = "false: no fog on the ground" }),
	make = function(w: any, o: any)
		local f = Frame.new(w, o, 108)
		local lake = o.lake ~= false
		local shapes: { any } = { { "hill", x = 6, z = -66, r = 40, high = 7, steep = 0.3 } }
		if lake and f.w.style.path.kind == "ground" then
			table.insert(shapes, { "pond", x = -62, z = 8, r = 30, rz = 36, deep = 9, level = 4 })
		end
		f:base({ hills = 3.4, shapes = shapes, water = if lake and f.w.style.path.kind == "ground" then 4 else nil })
		f:level(0, 0, 44, 44, 26)
		f:put(o.landmark or "landmark", 6, -58, { landmark = true, face = { 0, 0 } })
		f:open({ 11, 88 }, { 6, -58 })
		-- the fire is the middle; everything looks at it
		f:put("campfire", 0, 0, { seats = 4, range = 46, light = 3 })
		local n = o.tents or 3
		for i = 1, n do
			local a = math.rad(-66 - (i - 1) * 45)
			f:level(math.sin(a) * 25, math.cos(a) * 25, 14, 14, 9)
			f:put("tent", math.sin(a) * 25, math.cos(a) * 25, { face = { 0, 0 }, cloth = ({ "cloth", "accent2", "cloth2" })[i % 3 + 1] })
		end
		if o.cabin ~= false then
			f:put("house", 38, -20, { face = { 4, 0 }, inside = true })
			f:put("wood-pile", 25, -32, { face = { 0, -10 } })
			f:put("stump", 21, -23, { axe = true })
		end
		f:put("notice-board", 24, 30, { face = { 12, 62 } })
		f:put("log-seat", -9, 13, {})
		cluster(f, -22, 27, { 0, 0 })
		cluster(f, 34, 6, { 0, 0 })
		f:path({ { 14, 104 }, { 6, 74 }, { 15, 46 }, { 4, 13 } }, { width = 10 })
		f:path({ { 3, -11 }, { 9, -30 }, { 6, -44 } }, { width = 8 })
		for i, p in { { 19, 64 }, { 0, 52 }, { 22, 42 }, { 15, 33 }, { 11, -22 }, { 1, -38 }, { -20, -16 } } do
			f:put("lamp", p[1], p[2], { turn = i * 55, shadows = i == 4 })
		end
		f:put("ground-lantern", 3.4, 14, {})
		if lake and w.ground then
			local level = w.ground.water or 4
			f:path({ { -10, 6 }, { -24, 8 }, { -33, 9 } }, { width = 7, main = false })
			f:put("dock", 0, 0, { from = { -32, 9 }, to = { -56, 7 }, wide = 7, high = 2.2 })
			f:put("boat", -52, 18, { turn = 70 })
			f:put("lily-pads", -70, 20, { y = level })
			f:put("lily-pads", -58, -14, { y = level })
			f:scatter("reeds", { count = 16, x = -62, z = 8, r = 42, gap = 4, low = level - 1.4, high = level + 1.6, slope = 1.2, tall = false })
			f:put("fireflies", -54, 6, { w = 50, rate = 7 })
		end
		if o.mist ~= false then
			f:put("mist", 10, -44, { w = 90 })
			f:put("mist", -26, 52, { w = 60, rate = 3 })
		end
		f:put("fireflies", 20, -40, { w = 44 })
		group(f, 22, 20, 2)
		f:put("person", -5.8, 2.7, { face = { 0, 0 }, pose = "sit" })
		-- the wood: a dense ring, then single trees with gaps that one looks into
		f:scatter("tree", { count = 14, r = 68, hole = 46, gap = 18, ways = 9 })
		f:scatter("tree", { count = 34, r = 104, hole = 68, gap = 16, ways = 9, with = if f.style == "lantern" then { simple = true } else nil })
		f:scatter({ "bush", "rock", "bush", "bush" }, { count = 20, r = 98, hole = 34, gap = 7, groups = 9, ways = 4, slope = 0.9 })
		f:scatter("grass", { count = 26, r = 92, hole = 20, gap = 4, groups = 10, ways = 2, tall = false })
		f:scatter("rock", { count = 6, r = 60, hole = 34, gap = 20, with = { scale = 1.8 } })
		return f:finish({
			spawn = { 11, 88 }, goal = { 6, 26, -50 },
			views = { { "At the fire", 4, 24, { -8, 6, -22 } }, { "From the tents", -24, -22, { 20, 6, 10 } }, { "At the water", -36, 24, { -10, 16, -40 } } },
			above = { { 74, 84, 96 }, { 0, 0, -8 } },
		})
	end,
}

-- ----------------------------------------------------------------------------------------------- farm

Wild.farm = {
	say = "A farm: barn, house and windmill around a yard, fields in every stage, a fence with sheep, a pond.", size = { 240, 60, 220 },
	options = options({ inside = "false: no furnished house (cheaper)" }),
	make = function(w: any, o: any)
		local f = Frame.new(w, o, 118)
		local soft = f.w.style.path.kind == "ground"
		f:base({ hills = 2.6, water = if soft then 3.4 else nil, shapes = if soft then { { "hill", x = -48, z = -78, r = 52, high = 15, steep = 0.34 }, { "pond", x = -58, z = 22, r = 17, rz = 13, deep = 5, level = 3.4 } } else {} })
		f:level(4, -10, 70, 60, 24)
		f:put(o.landmark or "windmill", -48, -78, { landmark = true, face = { 6, 20 } })
		f:open({ 8, 100 }, { -48, -78 })
		f:put("barn", 44, -34, { face = { 6, 0 }, inside = false })
		f:put("house", -26, -26, { face = { 4, 10 }, inside = if o.inside == false then false else nil })
		f:put("well", 6, -10, {})
		f:put("tree", 20, -56, { scale = 1.6 })
		for i, p in { { 46, 20, 1, 24, 18 }, { 78, 14, 2, 24, 22 }, { 52, 48, 4, 26, 18 }, { 84, 46, 3, 20, 18 } } do
			if w.ground or p[1] < 100 then
				f:put("field", p[1], p[2], { turn = -4 + i * 2, stage = p[3], w = p[4], d = p[5] })
			end
		end
		f:put("scarecrow", 66, 32, { face = { 10, 60 } })
		f:put("scarecrow", 88, 2, { face = { 20, 60 } })
		f:line("fence", { { 30, 4 }, { 30, 62 }, { 98, 62 } })
		f:line("fence", { { -20, 22 }, { -22, 56 }, { -66, 58 }, { -84, 30 }, { -72, 4 }, { -40, 2 } })
		for i = 1, 6 do
			f:put("sheep", -36 - f.random:number(0, 12) - (i % 2) * 12, 36 + f.random:number(-6, 12), {})
		end
		f:put("hay", 26, -18, {})
		f:put("hay", 32, -10, { n = 1 })
		f:put("cart", 18, 14, { turn = 200, load = "pumpkins" })
		cluster(f, 14, -34, { 6, 0 })
		cluster(f, -8, -36, { 4, 0 })
		for i = 1, 5 do
			f:put("chicken", 10 + f.random:number(-7, 7), 2 + f.random:number(-5, 6), { seed = i })
		end
		f:put("cat", -16, -13, {})
		f:put("person", 12, 8, { face = { 8, 60 }, pose = "wave", hat = "straw", job = "apron" })
		f:put("person", 58, 24, { face = { 46, 20 }, item = "broom", hat = "straw" })
		f:path({ { 10, 112 }, { 3, 76 }, { 10, 38 }, { 5, 2 } }, { width = 12 })
		f:path({ { -2, -4 }, { -8, -46 }, { -30, -60 }, { -46, -64 } }, { width = 8, main = false })
		for i, p in { { -4, 88 }, { 17, 58 }, { 1, 26 }, { 22, -4 }, { -9, -14 } } do
			f:put("lamp", p[1], p[2], { turn = i * 80 })
		end
		f:put("signpost", 16, 74, {})
		f:scatter({ "tree", "tree", "bush" }, { count = 24, r = 118, hole = 78, gap = 17, groups = 9, ways = 12 })
		f:scatter({ "bush", "rock" }, { count = 16, r = 112, hole = 40, gap = 7, groups = 7, slope = 0.8 })
		f:scatter("grass", { count = 24, r = 108, gap = 4, groups = 9, ways = 2, tall = false })
		return f:finish({
			spawn = { 8, 100 }, goal = { -40, 22, -70 },
			views = { { "In the yard", 14, 26, { -10, 8, -30 } }, { "At the fields", 70, 72, { 30, 8, -34 } }, { "From the hill", -32, -56, { 50, 0, 30 } } },
			above = { { 112, 80, 128 }, { 0, 0, -4 } },
		})
	end,
}

return Wild

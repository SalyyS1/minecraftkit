--!strict
-- @part world/plans/square | a market square between timber houses below a castle hill: the hearth village, and the square of the giant knight | needs world/plans/frame
--
--   w:compose("keep-square")                                -- always the same place: the inn, the bakery, the knight on the hill
--   w:compose("village", { landmark = "keep" })             -- in the style hearth: the same bones, other houses with every seed
--
-- One idea carries the place: a road of stone leads the eye from the visitor over the square and up to whoever stands on the hill.
-- Warm things (bread, lanterns, windows) stand low at the sides, cool stone lies in the middle, green closes it all around.

local Frame = require("./frame")

local Square: { [string]: any } = {}

local sin, cos, rad = math.sin, math.cos, math.rad

-- Bush, grass and lavender grow in groups at a wall, a trunk or a kerb; between them the lawn stays open. { x, z, size, bushes, tufts, lavender }
local GREEN = {
	{ -33.6, 31, 1, 1, 3, 1 }, { -36, 53.4, 1, 1, 3, 1 }, { -62, 35.6, 1.2, 2, 2, 0 }, { 14.4, 55, 1, 1, 3, 1 }, { 37, 49, 1, 1, 2, 0 }, { 62, 42, 1.3, 2, 2, 0 },
	{ 37, 17.6, 1, 1, 2, 1 }, { 33.6, 33.6, 0.9, 0, 4, 1 }, { -8.4, -35, 1, 2, 2, 0 }, { 17.4, -35.6, 1, 1, 2, 0 }, { 51, -30, 1.3, 2, 1, 0 }, { -36, -36, 1.3, 2, 1, 0 },
	{ 21.6, -58, 0.9, 1, 3, 0 }, { -0.6, -62, 1, 1, 2, 0 }, { 28.6, -84, 1.1, 2, 2, 0 }, { 6.4, 29, 0.8, 0, 3, 1 }, { -21, 28, 0.8, 0, 3, 0 }, { 44, 22, 1, 1, 1, 0 },
	{ -4, 84, 1, 1, 3, 1 }, { -50, 78, 1.1, 1, 3, 1 }, { 26, 78, 1, 1, 2, 1 },
}
-- Flowers in the open lawn, few and in loose groups: { x, z, how many }
local MEADOW = {
	{ 3, 70, 6 }, { 8, 74, 4 }, { 24, 44, 6 }, { -34, 66, 6 }, { -27, 45, 4 }, { 52, 34, 6 }, { -54, 54, 6 }, { -8, 98, 5 },
}

local function build(w: any, o: any, fixed: boolean): any
	local f = Frame.new(w, o, 118)
	local random = f.random
	local up = 14 -- how high the castle stands over the square
	f:base({
		hills = 1.2, level = 8, ring = 172, wood = 118, forest = 100,
		shapes = { { "plateau", x = 38, z = -160, r = 38, rz = 32, level = 8 + up, edge = 52, wild = 0.1 } },
	})
	f:level(-0.5, -4, 78, 66, 22)
	f:level(4, 64, 128, 62, 24)
	local entry, climb = o.entry ~= false, o.climb ~= false and o.landmark ~= false
	local name = w.style.names
	local flip = not fixed and o.mirror == true
	local m = if flip then -1 else 1
	-- every place below is written for the plain layout; mirror = true swaps left and right
	local function put(id: string, x: number, z: number, turn: number?, more: any?): any
		local own = if more then table.clone(more) else {}
		if own.face then
			own.face = { own.face[1] * m, own.face[2] }
		else
			own.turn = (turn or 0) * m
		end
		return f:put(id, x * m, z, own)
	end
	local function lines(list: { { number } }): { { number } }
		local out = {}
		for i, p in list do
			out[i] = { p[1] * m, p[2] }
		end
		return out
	end

	-- the floor: one square with round corners, a way in, a way up
	local sx, sz = f:at(-0.5 * m, -4)
	w:pave({ x = sx, z = sz, w = 64, d = 53, turn = f.turn, round = 9 })
	if entry then
		f:path(lines({ { -74, 168 }, { -58, 140 }, { -40, 108 }, { -19, 72 }, { -9, 40 }, { -5, 20 } }), { width = 12 })
	end
	if climb then
		f:path(lines({ { 4, -26 }, { 9, -64 }, { 19, -100 }, { 31, -134 } }), { width = 12, even = 24 })
	end

	-- the castle first: it owns the line of sight
	local id = o.landmark or "knight-castle"
	if o.landmark ~= false then
		put(id, 38, -160, -7, { landmark = true, scale = if id == "knight-castle" then 0.82 elseif id == "keep" then 1.3 else nil, high = if id == "keep" then 56 else nil, name = if fixed then "Old Keep" else nil })
		f:sight({ -24 * m, 78 }, { 38 * m, -160 }, 40)
		f:sight({ -1 * m, -13 }, { 38 * m, -160 }, 34)
	end
	f:sight({ -40 * m, 112 }, { 4 * m, -20 }, 44)

	-- houses: the inn, a gable, a cottage at the back, the bakery. No two look the same way.
	local function wide(a: number, b: number): number
		return if fixed then a else a + random:number(-b, b)
	end
	put("inn", -44, -10, 78, { text = name[1], nail = fixed or name[1] == "The Bent Nail" or nil, name = name[1] })
	local n = o.houses or (if fixed then 9 else 7)
	if n > 1 then
		put("gable-house", -22, -46, 14, { w = wide(20, 1), d = 25, rise = wide(17, 1.4), upper = 9.4, glow = 0.5, dormer = if fixed or random:chance(0.6) then 1 else nil, box = true, chimney = 1 })
	end
	if n > 2 then
		put("porch-cottage", 36, -42, -24, { rise = wide(12.5, 1) })
	end
	if n > 3 then
		put("gable-house", 47, 4, -84, { w = wide(22, 1), d = 25, rise = wide(14.5, 1), stone = 9, upper = 8.4, glow = 0.55, dormer = -1, chimney = -1, door = 4.8, window = -4.6, shutters = true, name = "Bakery" })
	end
	-- the upper town: cheap copies that nobody walks up to
	for i, h in { { -27, -98, 26, 15, 13 }, { -58, -88, 44, 14, 15 }, { -86, -58, 62, 16, 12 }, { 100, -84, -58, 16, 14 } } do
		if i <= n - 5 then
			put("gable-house", h[1], h[2], h[3], { w = wide(h[4], 1), d = h[4] + 5, rise = wide(h[5], 1.5), stone = 7, upper = 7.4, glow = 0.5, chimney = if i % 2 == 0 then 1 else -1, far = true })
		end
	end
	if n > 4 then
		put("chapel", 72, -102, -34)
	end
	put("tower-mill", 116, -54, -62)

	-- the market side: warm and full. The stall looks at those who arrive.
	put("bread-stall", 20, 12, -60)
	put("bread-shelf", 25.6, 20.2, -70, { gone = { 12 }, text = if fixed then "Twenty Loaves" else nil })
	local function atStall(x: number, z: number): (number, number)
		local a = rad(-60)
		return 20 + x * cos(a) + z * sin(a), 12 - x * sin(a) + z * cos(a)
	end
	local bx, bz = atStall(-7.4, 8.6)
	put("slate", bx, bz, -30, { text = if fixed then "last loaves\nhalf price" else "warm bread\nuntil dusk" })
	bx, bz = atStall(0.6, 5.6)
	put("bread-tub", bx, bz, 10)
	for i, p in { { -7.6, 1.4, 1.05, 20 }, { -8.8, -1, 0.92, 70 }, { -7, -1.6, 0.8, 130 } } do
		bx, bz = atStall(p[1], p[2])
		put("flour-sack", bx, bz, p[4], { scale = p[3], open = i == 1 or nil })
	end
	-- the quiet side: a table at the inn, barrels at the wall
	put("inn-table", -26.6, 9.6, 10)
	for _, p in { { -22.6, -18.4, 1.05, 10 }, { -20, -21.4, 0.95, 80 }, { -23.4, -22.2, 1.1, 150 } } do
		put("barrel", p[1], p[2], p[4], { scale = p[3] })
	end
	for _, p in { { 30, -14, 8, 0.95 }, { 30.4, -17.8, -14, 0.8 } } do
		put("crate", p[1], p[2], p[3], { scale = p[4] })
	end
	put("tiled-well", 6, -8, 20)
	if fixed then
		put("pack-tower", -12, 6, 10)
	end
	put("pumpkin-cart", 19, -25.4, 62)
	put("pumpkin", 24.6, -21.8, 40)
	put("pumpkin", 27, -23.6, 200, { scale = 0.8 })
	f:hang("pennants", { -7.9 * m, 19.4, -34.6 }, { 27.6 * m, 19.2, -30.7 }, { sag = 4 })
	local far, inn, mill = { f:at(38 * m, -160) }, { f:at(-44 * m, -10) }, { f:at(116 * m, -54) }
	put("arrow-post", 2.2, 47, -6, if fixed then { arms = { { "Old Keep", 6, 1 }, { "The Bent Nail", -8, -1 }, { "The Mill", 14, 1 } } } else { to = { { "The Castle", far[1], far[2] }, { name[1], inn[1], inn[2] }, { "The Mill", mill[1], mill[2] } } })
	-- lamps lead from the road to the hill
	for _, l in { { -45, 80, 44 }, { -32.4, 52, 40 }, { -21, 38.4, 196 }, { -3.4, -43, 30 }, { 27, -25.6, -150 }, { -14, -25, 40 }, { 21.6, -72, 200 } } do
		if (entry or l[2] < 45) and (climb or l[2] > -40) then
			put("arm-lamp", l[1], l[2], l[3])
		end
	end

	-- gardens and walls
	put("garden-beds", -48, 27, 8)
	f:line("dry-wall", lines({ { -30, 29 }, { -36, 37.6 }, { -52, 42 }, { -68, 38 } }), { high = 3 })
	f:line("dry-wall", lines({ { 12, 58 }, { 30, 53 }, { 50, 50 }, { 68, 42 }, { 86, 38 } }), { high = 3 })
	if climb then
		f:line("dry-wall", lines({ { -6, -58 }, { -2, -74 }, { 4, -90 }, { 11, -106 } }), { high = 2.8 })
	end
	if o.field ~= false then
		put("pumpkin-patch", 44, 69, -22)
		for _, one in { { { 28, 73 }, { 33, 57.5 } }, { { 33, 57.5 }, { 45, 58 } }, { { 59, 63.5 }, { 57, 79 } } } do
			f:line("fence", lines(one), { kind = "rail" })
		end
	end
	put("old-tree", 38, 32, 40)
	for _, t in { { 66, 14, 1.15 }, { 78, -8, 1 }, { -76, 22, 1.1 }, { -84, 2, 1 }, { -68, -40, 1.1 }, { 66, -30, 1.05 }, { 76, 62, 1.1 }, { -70, 84, 1.05 }, { 60, 92, 1 }, { 22, 104, 1.05 } } do
		put("round-tree", t[1], t[2], t[1] * 31, { scale = t[3] })
	end
	for i, s in { { 9.4, 51.4, 50, 1.02 }, { 5.4, 60.6, 200, 0.97 }, { 13.4, 63, -70, 0.66 } } do
		put("sheep", s[1], s[2], s[3], { scale = s[4], graze = i == 2 })
	end
	for i, s in MEADOW do
		put("flowers", s[1], s[2], i * 40, { n = s[3], look = if i % 3 == 0 then "gold" else nil })
		put("tuft", s[1] + 2.6, s[2] - 1.4, i * 70)
	end
	for _, g in GREEN do
		local k = g[3]
		for i = 1, g[4] do
			local a = i * 2.4 + g[1]
			put("bush", g[1] + sin(a) * (i - 1) * 2.4 * k, g[2] + cos(a) * (i - 1) * 1.6 * k, random:number(0, 360), { scale = k * (1.15 - i * 0.18) * random:number(0.86, 1.12) })
		end
		for i = 1, g[5] + g[6] do
			local a, d = random:number(0, 6.28), random:number(1.6, 3.4) * k
			put(if i > g[5] then "lavender" else "tuft", g[1] + sin(a) * d, g[2] + cos(a) * d, i * 70)
		end
	end

	if o.people ~= false then
		put("person", 20.5, 11.8, -56, { lift = 1.35, job = "apron", hat = "cap", pose = "hold", item = "none", body = "soft", name = "Baker" })
		put("person", 12.6, 12.8, 98, { pose = "point", hat = "straw", hair = "bun", job = "vest", body = "softer" })
		put("person", -22.2, 7.6, -70, { pose = "talk", hat = "none", hair = "none", beard = true, job = "apron", body = "soft", scale = 1.06 })
		put("person", -29.9, 9.9, 95, { pose = "sit", item = "mug", hat = "none", hair = "short", job = "vest" })
		put("person", 1.4, -9.6, 84, { pose = "work", hat = "band", hair = "long", job = "apron", body = "softer" })
		put("person", -10, 21.5, 150, { pose = "wave", hat = "cap", beard = true, item = "none", body = "soft" })
		put("cat", 11.4, 5.6, 60, { look = -24 })
		if fixed then
			put("potling", 17.6, 21.4, -62, { pose = "run", loaf = true, look = 14 })
		end
	end
	return f:finish({
		spawn = { -30 * m, 90 }, goal = { 26 * m, 30, -150 }, aside = 0,
		views = {
			{ "On the square", -24, 21, { 18 * m, 3, -14 }, 12 }, { "Up to the hill", -1, -14, { 32 * m, 22, -150 }, 8 }, { "At the stall", 6, 22, { 22 * m, 3, 10 }, 8 }, { "Back to the road", 12, -20, { -30 * m, 6, 40 }, 12 },
		},
		above = { { -92 * m, 88, 92 }, { 6 * m, 0, -30 } },
	})
end

Square["keep-square"] = {
	say = "The market square below a giant stone knight: inn, bakery, stall with twenty loaves, a road up to his castle. Always the same place.", size = { 260, 118, 300 },
	options = { spawn = "false: no start here", views = "false: no cameras", backdrop = "false: no horizon", landmark = "another piece on the hill (knight-castle), or false", people = "false: nobody stands there", field = "false: no pumpkin patch", entry = "false: you lead the way in yourself", climb = "false: no road up the hill" },
	make = function(w: any, o: any)
		return build(w, o, true)
	end,
}

Square.build = { hidden = true, make = build }

return Square

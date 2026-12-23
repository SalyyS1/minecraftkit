--!strict
-- @part world/plans/town | places where people live: plaza, main street, village around a green, farm, market | needs world/plans/frame
--
--   w:compose("plaza", { x = 0, z = 0, landmark = "clock-tower", houses = 6 })
--   w:compose("village", { x = 0, z = -60, turn = 20 })
--
-- What every plan keeps: a main way of 11 to 15 studs that leads from the start to the landmark, the landmark about three
-- times as high as the houses, nothing tall in the line of sight, houses turned to the place and never in one row.

local Frame = require("./frame")
local Square = require("./square") :: any

local Town: { [string]: any } = {}

local COMMON = { spawn = "false: no start here", views = "false: no cameras", backdrop = "false: no horizon", landmark = "id of the piece that stands highest (village: false = you put it yourself)" }
local function options(more: { [string]: string }): { [string]: string }
	local all = table.clone(COMMON)
	for key, value in more do
		all[key] = value
	end
	return all
end

-- Landmarks that fit on the middle of a square; the large ones stand behind it.
local SLIM = { sunny = "giant-gumball", island = "lighthouse", hearth = "clock-tower", lantern = "lantern-tree", neon = "sign-tower", orbit = "reactor" }

local function names(f: any): () -> string
	local list = f.random:shuffle(f.w.style.names)
	local i = 0
	return function(): string
		i += 1
		return list[(i - 1) % #list + 1]
	end
end

-- Small things that stand together: one large, two small, turned to each other. Never a row.
local CLUSTERS: { any } = {
	{ { "crates", 0, 0 }, { "barrel", 4.6, 1.4 }, { "sacks", -5.2, 1.8 } },
	{ { "barrels", 0, 0 }, { "crate", 5.4, -0.6 } },
	{ { "cart", 0, 0, 24 }, { "crate", 6.2, 1.2 }, { "barrel", -5.4, 2.6 } },
	{ { "wood-pile", 0, 0 }, { "stump", 5.8, 2.6 } },
	{ { "pots", 0, 0 }, { "barrel", -3.8, -0.4 } },
}
local BY_STYLE: { [string]: any } = {
	sunny = { { { "toy-rock", 0, 0 }, { "toy-flowers", 4, 1 }, { "toy-bush", -4.6, 0.4 } }, { { "crate", 0, 0 }, { "crate", 3.9, 0.8 }, { "toy-flowers", -3.4, 1.4 } } },
	neon = { { { "trash", 0, 0 }, { "crates", -7, 0.6 } }, { { "vending", 0, 0 }, { "vending", 4.7, 0 }, { "trash", -4.6, 0.4 } }, { { "planter", 0, 0 }, { "bench", 0, 3.4 } } },
	orbit = { { { "cargo", 0, 0 }, { "cargo", 7.6, -0.6 } }, { { "grow-box", 0, 0 }, { "grow-box", 9.4, 0 } } },
}
local function cluster(f: any, x: number, z: number, face: { number })
	local sets = BY_STYLE[f.style] or CLUSTERS
	local set = sets[f.random:whole(1, #sets)]
	local a = math.atan2(face[1] - x, face[2] - z)
	local c, s = math.cos(a), math.sin(a)
	for _, one in set do
		local px, pz = x + one[2] * c + one[3] * s, z - one[2] * s + one[3] * c
		f:put(one[1], px, pz, { turn = math.deg(a) + (one[4] or 0) + f.random:number(-9, 9) })
	end
end
Town.cluster = { hidden = true, make = cluster }

-- People who look at each other or at a place: a group is better than single ones.
local function group(f: any, x: number, z: number, n: number, o: any?)
	for i = 1, n do
		local a = i * 2 * math.pi / n + f.random:number(-0.4, 0.4)
		local with = if o then table.clone(o) else {}
		with.face = { x, z }
		with.seed = i
		with.pose = with.pose or ({ "talk", "hips", "stand", "wave" })[i % 4 + 1]
		f:put("person", x + math.sin(a) * 2.7, z + math.cos(a) * 2.7, with)
	end
end
Town.group = { hidden = true, make = group }

-- Do two turned rectangles { x, z, half wide, half deep, turn } lie over each other?
local function clash(a: { number }, b: { number }): boolean
	local function apart(p: { number }, q: { number }): boolean
		local t = math.rad(p[5])
		for _, v in { { math.cos(t), -math.sin(t), p[3] }, { math.sin(t), math.cos(t), p[4] } } do
			local far = math.abs((q[1] - p[1]) * v[1] + (q[2] - p[2]) * v[2])
			local u = math.rad(q[5])
			local reach = v[3] + math.abs(math.cos(u) * v[1] - math.sin(u) * v[2]) * q[3] + math.abs(math.sin(u) * v[1] + math.cos(u) * v[2]) * q[4]
			if far > reach then
				return true
			end
		end
		return false
	end
	return not apart(a, b) and not apart(b, a)
end

-- ----------------------------------------------------------------------------------------------- plaza

Town.plaza = {
	say = "A round paved square with a landmark in the middle, houses that close it, lamps, benches and a way that leads in.", size = { 190, 70, 200 },
	options = options({ r = "radius of the paved place (33)", houses = "how many houses around it (6)", inside = "false: no furnished houses (cheaper)", stalls = "how many stalls (2)", water = "true: a fountain at the foot of the landmark" }),
	make = function(w: any, o: any)
		local r, n = o.r or 33, o.houses or 6
		local f = Frame.new(w, o, r + 74)
		f:base({ hills = 1.6 })
		local name = names(f)
		f:level(0, -2, r * 2 + 52, r * 2 + 52, 26)
		f:paved(0, 0, r)
		local id = o.landmark or SLIM[f.style] or "landmark"
		f:open({ -34, r + 58 }, { 0, 0 })
		f:put(id, 0, -3, { landmark = true, turn = -8, scale = if id == "giant-gumball" then 0.84 else nil, y = if id == "reactor" then f:height(0, 0) else nil })

		-- houses close the square; the entry (+z) stays open, and so does a gap where one sees far
		local open = 74
		for i = 1, n do
			local a = open / 2 + 18 + (360 - open - 36) * (i - 0.5) / n + f.random:number(-3, 3)
			local far = r + 16 + f.random:number(0, 5)
			local rad = math.rad(a)
			local x, z = math.sin(rad) * far, math.cos(rad) * far
			local shop = i % 2 == 1
			-- the two at the entry look half at those who arrive: nobody is greeted by side walls
			local entry = a < 78 or a > 282
			f:put(if shop and f.style ~= "neon" and f.style ~= "orbit" and f.style ~= "lantern" then "shop" else "house", x, z, { face = if entry then { x * 0.12, z + 17 } else { x * 0.2, z * 0.2 }, text = if shop then name() else nil, inside = if o.inside == false or i > n / 2 + 1 then false else nil })
			-- something at the corner of every house
			local b = math.rad(a + 180 / n)
			if i < n and i % 2 == 1 then
				cluster(f, math.sin(b) * (r + 5), math.cos(b) * (r + 5), { 0, 0 })
			end
		end

		-- the way in
		f:path({ { -46, r + 76 }, { -34, r + 58 }, { -10, r + 26 }, { 0, r - 3 } }, { width = 14 })
		for _, side in { -1, 1 } do
			f:put("banner", side * 11.5, r + 4, { face = { -20, r + 60 } })
		end
		f:put("lamp", -50, r + 48, { turn = 30 })
		f:put("lamp", 13, r + 26, { turn = 210 })
		-- lamps in a circle, benches between them that look to the middle
		for i = 1, 4 do
			local a = math.rad(i * 90 - 45)
			f:put("lamp", math.sin(a) * (r - 2.6), math.cos(a) * (r - 2.6), { turn = i * 90 + 135 })
		end
		for i, a in { 90, 270 } do
			local t = math.rad(a)
			f:put(if i % 2 == 0 and f.style ~= "sunny" then "planter" else "bench", math.sin(t) * (r - 7), math.cos(t) * (r - 7), { face = { 0, 0 } })
		end
		for i = 1, if f.style == "orbit" then 0 else o.stalls or 2 do
			local a = math.rad(if i % 2 == 1 then 36 + i * 3 else -38 - i * 3)
			f:put(if f.style == "neon" then "food-stand" else "stall", math.sin(a) * (r - 8), math.cos(a) * (r - 8), { face = { 0, r - 12 }, goods = ({ "fruit", "bread", "toys", "potions" })[i % 4 + 1], text = name() })
		end
		-- ropes with flags from lamp to lamp
		for i = 1, if f.style == "orbit" or f.style == "sunny" then 0 else 3 do
			local a, b = math.rad(i * 90 - 45), math.rad(i * 90 + 45)
			f:hang(if f.style == "neon" or f.style == "lantern" then "string-lights" else "bunting", { math.sin(a) * (r - 2.6), 10.2, math.cos(a) * (r - 2.6) }, { math.sin(b) * (r - 2.6), 10.2, math.cos(b) * (r - 2.6) }, { sag = 3.4 })
		end
		group(f, -14, 6, 3)
		f:put("person", 21, 2, { face = { 2, 18 }, pose = "wave", hat = if f.style == "orbit" then "none" else nil, job = if f.style == "orbit" then "suit" else nil })
		-- trees between and behind the houses, in groups
		f:scatter({ "tree", "tree", "bush" }, { count = 13, r = r + 56, hole = r + 14, gap = 17, groups = 6, ways = 12 })
		f:scatter({ "bush", "rock", "grass" }, { count = 20, r = r + 54, hole = r + 6, gap = 5, groups = 7, ways = 4, slope = 0.8 })
		return f:finish({
			spawn = { -34, r + 58 }, goal = { 0, 26, -3 }, aside = -13,
			views = { { "On the square", 2, r * 0.56, { -18, 11, -20 } }, { "In front of the houses", -r * 0.5, -r * 0.2, { r * 0.7, 9, -r * 1.2 } }, { "Back to the entry", 6, -r + 5, { 0, 8, r } } },
			above = { { r * 1.7, 62, r * 2.3 }, { 0, 6, -4 } },
		})
	end,
}

-- ----------------------------------------------------------------------------------------------- main street

Town["main-street"] = {
	say = "A street with a bend: houses on both sides, lamps, signs and small things, and the landmark at its end.", size = { 150, 80, 260 },
	options = options({ long = "length of the street (170)", bend = "how far it swings to the side (30)", width = "walking width (13)", inside = "false: no furnished houses (cheaper)", floors = "floors of city blocks (4 to 7)" }),
	make = function(w: any, o: any)
		local long, bend = o.long or 170, o.bend or 30
		local f = Frame.new(w, o, long / 2 + 46)
		f:base({ hills = 1.8 })
		local name = names(f)
		local half = long / 2
		local city = f.style == "neon"
		local points = { { 0, half + (if city then 40 else 8) }, { 1, half * 0.42 }, { -bend * 0.2, half * 0.08 }, { -bend * 0.8, -half * 0.42 }, { -bend, -half } }
		local curve = Frame.curve(points, 8)
		local way = Frame.way(curve)
		local width = o.width or (if city then 26 else 13)
		local walk = if city then 10 else 0
		-- the street is level, so that doors on both sides fit
		for i = 0, 8 do
			local x, z = way:at(way.long * i / 8)
			f:level(x, z, 96, long / 6, 24)
		end
		-- the landmark stands where the street ends, a little to the side of its axis: one sees it from everywhere
		local ex, ez, et = way:at(way.long)
		local t = math.rad(et)
		local mark = o.landmark or SLIM[f.style] or "landmark"
		local mx, mz = ex + math.sin(t) * 40, ez + math.cos(t) * 40
		f:put(mark, mx, mz, { landmark = true, face = { ex, ez } })
		f:open({ points[1][1], points[1][2] }, { mx, mz })
		-- houses: a different step back each time, now and then a gap with a tree
		local id = f.w.style.pieces.house.is
		local wide = if city then 28.8 elseif f.style == "orbit" then 31 else 31
		local gap = if city then 0 else 5
		for _, side in { -1, 1 } do
			local s = if city then 6 + side * 5 elseif side < 0 then 24 else 30
			local i = 0
			local before: { number }? = nil
			while s < way.long - 8 do
				i += 1
				local step = if city then 0 else f.random:number(0.5, 4)
				local x, z, turn, a, px, pz
				-- on the inner side of a bend houses need more way, or they would stand in each other
				repeat
					x, z, turn = way:at(s)
					a = math.rad(turn)
					local back = width / 2 + walk + (if city then 12.6 else 15.4) + step
					px, pz = x + math.cos(a) * back * side, z - math.sin(a) * back * side
					local own = { px, pz, wide / 2 - (if city then 0 else 0.3), if city then 12.4 else 13.6, turn }
					local free = before == nil or not clash(own, before :: any)
					if free then
						before = own
					else
						s += 0.5
					end
				until free or s > way.long
				if s > way.long - 8 then
					break
				end
				if not city and i % 4 == 3 then
					before = nil
					-- a gap: a tree, a bench below it, things of the neighbours
					local tx, tz = x + math.cos(a) * (width / 2 + 10) * side, z - math.sin(a) * (width / 2 + 10) * side
					f:put("tree", tx, tz, { scale = 1.25 })
					f:put("bench", x + math.cos(a) * (width / 2 + 4) * side, z - math.sin(a) * (width / 2 + 4) * side, { face = { x, z } })
					s += wide * 0.72
				else
					local shop = (i + (if side < 0 then 1 else 0)) % 2 == 0
					local real = if shop and not city and f.style ~= "orbit" and f.style ~= "lantern" then "shop" else "house"
					f:put(real, px, pz, {
						face = { x, z }, text = if shop or city then name() else nil, inside = if o.inside == false or i % 2 == 0 then false else nil,
						floors = if city then o.floors or f.random:whole(3, 7) elseif id == "timber-house" and i % 3 == 1 then 2 else nil,
						tall = if city and i % 2 == 0 then ({ "HOTEL", "KARAOKE", "ARCADE", "NOODLES" })[f.random:whole(1, 4)] else nil,
					})
					if not city then
						local cx, cz, ct = way:at(math.min(s + wide * 0.5, way.long))
						local b = math.rad(ct)
						if f.random:chance(0.7) then
							cluster(f, cx + math.cos(b) * (width / 2 + 5.4) * side, cz - math.sin(b) * (width / 2 + 5.4) * side, { cx, cz })
						end
					end
					s += wide + gap
				end
			end
		end
		if city then -- the street does not end behind the back of a new player
			f:put("city-block", 0, half + 55, { face = { 0, 0 }, w = 46, floors = 5, sides = false, text = name() })
		end
		f:path(points, { width = width, round = true, walk = walk })
		-- lamps take turns left and right
		local s, side = if city then 58 else 12, 1
		while s < way.long do
			local x, z, turn = way:at(s)
			local a = math.rad(turn)
			local off = (width / 2 + (if city then 2.4 else 1.4)) * side
			f:put("lamp", x + math.cos(a) * off, z - math.sin(a) * off, { turn = turn + (if side > 0 then 180 else 0) })
			side = -side
			s += if city then 32 else 25
		end
		-- something hangs across the street in two places
		if city then -- cars at the kerb, small things in groups of three at the walls, nothing in between
			for i, at in { 0.36, 0.56, 0.78 } do
				local x, z, turn = way:at(way.long * at)
				local a, side = math.rad(turn), if i % 2 == 0 then 1 else -1
				f:put("car", x + math.cos(a) * side * (width / 2 - 4.6), z - math.sin(a) * side * (width / 2 - 4.6), { turn = turn + (if side > 0 then 180 else 0), kind = ({ "taxi", "car", "van" })[i] })
			end
			for i, at in { 0.27, 0.42, 0.6, 0.8 } do
				local x, z, turn = way:at(way.long * at)
				local a, side = math.rad(turn), if i % 2 == 0 then -1 else 1
				local off = (width / 2 + walk - 1.6) * side
				local face = { face = { x, z } }
				local along = function(by: number, out: number): (number, number)
					return x + math.cos(a) * (off - out * side) + math.sin(a) * by, z - math.sin(a) * (off - out * side) + math.cos(a) * by
				end
				for k, id in ({ { "vending", "vending", "trash" }, { "crates", "trash" }, { "planter", "bench" }, { "arcade", "arcade", "trash" } })[i] do
					local px, pz = along((k - 1) * 5.4 * (if id == "bench" then 1.6 else 1), 0)
					f:put(id, px, pz, face)
				end
			end
			local x, z, turn = way:at(way.long * 0.34)
			f:put("crosswalk", x, z, { turn = turn })
			local a = math.rad(turn)
			f:put("food-stand", x - math.cos(a) * (width / 2 + 5.6) + math.sin(a) * 14, z + math.sin(a) * (width / 2 + 5.6) + math.cos(a) * 14, { face = { x + math.sin(a) * 14, z + math.cos(a) * 14 }, text = "NOODLE 88" })
			f:put("mist", x, z - 30, { w = 50, rate = 3 })
		end
		for i, at in if city then { 0.5 } else { 0.3, 0.62 } do
			local x, z, turn = way:at(way.long * at)
			local a = math.rad(turn)
			local off = width / 2 + walk + 3.4
			local up = if city then 24 + i * 5 else 14
			f:hang(if city or f.style == "lantern" then "string-lights" else "bunting", { x + math.cos(a) * off, up, z - math.sin(a) * off }, { x - math.cos(a) * off, up + 1, z + math.sin(a) * off }, { sag = 3, lanterns = if city then true else nil })
		end
		local px, pz = way:at(way.long * 0.46)
		group(f, px + (if city then width / 2 + 5 else 2), pz, 2)
		local qx, qz = way:at(way.long * 0.7)
		group(f, qx - (if city then width / 2 + 5 else 3), qz, 3)
		if not city then
			f:scatter({ "tree", "tree", "bush" }, { count = 20, w = 190, d = long + 80, gap = 17, groups = 8, ways = 30 })
			f:scatter({ "bush", "grass", "rock" }, { count = 20, w = 130, d = long + 40, gap = 5, groups = 8, ways = 3, slope = 0.8 })
		end
		return f:finish({
			spawn = if city then { width / 2 + 2.6, half + 4 } else { 0, half + 3 }, goal = { mx, 30, mz }, aside = if city then 9 else -10,
			views = { { "In the bend", points[3][1] + 3, points[3][2] + 16, { mx, 24, mz } }, { "Shops at the side", 3, half * 0.62, { -26, 8, half * 0.3 } }, { "Back along the street", points[4][1], points[4][2], { 6, 8, half } } },
			above = { { 96, 74, half + 40 }, { -10, 4, -10 } },
		})
	end,
}

-- ----------------------------------------------------------------------------------------------- village around a green

Town.village = {
	say = "Houses around a green with a well and an old tree; gardens, a field, a barn; the landmark on a rise behind it.", size = { 260, 90, 280 },
	options = options({ houses = "how many houses (7)", r = "radius of the green (27)", inside = "false: no furnished houses (cheaper)", field = "false: no fields and barn", entry = "false: you lead the way in yourself", people = "false: nobody stands there (hearth)", mirror = "true: left and right change places (hearth)", climb = "false: you lead the way to the landmark yourself" }),
	make = function(w: any, o: any)
		if w.style.id == "hearth" then -- a paved market square below a castle hill instead of a green
			return Square.build.make(w, o, false)
		end
		local r, n = o.r or 27, o.houses or 7
		local f = Frame.new(w, o, 128)
		f:base({ hills = 3, shapes = { { "hill", x = -34, z = -104, r = 66, high = 20, steep = 0.42 }, { "hill", x = 92, z = -78, r = 48, high = 9 } } })
		local name = names(f)
		f:level(0, 0, r * 2 + 30, r * 2 + 30, 30)
		local id = o.landmark or f.w.style.pieces.landmark
		if o.landmark ~= false then
			f:put(id, -34, -106, { landmark = true, face = { 0, 0 }, scale = if id == "keep" then 1.15 else nil })
			f:open({ 8, 118 }, { -34, -106 })
		end
		-- houses: near and far in turns, each looks at the well
		local spots = { { 46, 62 }, { 84, 56 }, { 122, 64 }, { 236, 60 }, { 276, 55 }, { 314, 64 }, { 156, 60 }, { 200, 74 }, { 60, 96 } }
		for i = 1, math.min(n, #spots) do
			local a, far = math.rad(spots[i][1] + f.random:number(-4, 4)), spots[i][2] + f.random:number(-3, 3)
			local x, z = math.sin(a) * far, math.cos(a) * far
			local shop = i == 2 or i == 5
			f:put(if shop and f.style ~= "neon" and f.style ~= "orbit" and f.style ~= "lantern" then "shop" else "house", x, z, { face = { x * 0.1, z * 0.1 }, text = if shop then name() else nil, inside = if o.inside == false or i > 2 then false else nil, scale = 1 })
			-- a garden beside every second house
			if i % 2 == 1 and f.w.ground then
				local side = if i % 4 == 1 then 1 else -1
				local tx, tz = math.cos(a) * side, -math.sin(a) * side
				local gx, gz = x + tx * 24, z + tz * 24
				local free = true -- the neighbour's house stands there, or will
				for k = 1, math.min(n, #spots) do
					local b = math.rad(spots[k][1])
					free = free and (k == i or math.sqrt((math.sin(b) * spots[k][2] - gx) ^ 2 + (math.cos(b) * spots[k][2] - gz) ^ 2) > 27)
				end
				if free then
					f:put("field", gx, gz, { face = { x, z }, w = 12, d = 10, stage = i % 4 + 1 })
					f:put("fence", 0, 0, { points = { { gx + tx * 8 - math.sin(a) * 8, gz + tz * 8 - math.cos(a) * 8 }, { gx - tx * 8 - math.sin(a) * 8, gz - tz * 8 - math.cos(a) * 8 } } })
				end
			end
		end
		-- the green
		f:put(if f:soft() and f.style ~= "lantern" then "round-tree" else "tree", -11, -6, { scale = 1.3, seed = 3, leaf = if f.style == "hearth" then "leaf3" else nil })
		f:put("well", 6, 2, {})
		f:put("bench", -5.4, 4, { face = { 0, 30 } })
		f:put("log-seat", -14, 5, {})
		if o.field ~= false and f.w.ground then
			f:put("barn", 100, -62, { face = { 40, -20 }, inside = false })
			f:put("field", 78, -100, { turn = 14, w = 34, d = 22, stage = 3 })
			f:put("scarecrow", 82, -99, { face = { 0, 0 } })
			f:put("hay", 78, -52, {})
			f:put("cart", 72, -44, { turn = 120 })
			for i = 1, 5 do
				f:put("sheep", -78 + f.random:number(-9, 9), -26 + i * 6, {})
			end
			f:line("fence", { { -94, -34 }, { -98, 4 }, { -82, 20 } })
		end
		-- ways: in from the visitor, around the green, up to the landmark
		f:path(Frame.loop(r + 6, 16, 1.6, f.random), { width = 9, round = true })
		if o.entry ~= false then
			f:path({ { 9, 128 }, { 2, 92 }, { 9, 58 }, { 2, r + 7 } }, { width = 13 })
		end
		if o.climb ~= false then
			f:path({ { -10, -r - 4 }, { -4, -52 }, { -26, -72 }, { -34, -84 } }, { width = 10 })
		end
		if o.field ~= false then
			f:path({ { r + 5, -10 }, { 60, -28 }, { 82, -46 } }, { width = 8, main = false })
		end
		for i, p in { if o.entry ~= false then { -9, 86 } else { 14, 40 }, if o.entry ~= false then { 17, 62 } else { -12, 58 }, { -8, 50 }, { 26, 26 }, { -29, 22 }, { -30, -22 }, { 27, -25 }, { 4, -50 }, { -40, -70 } } do
			f:put("lamp", p[1], p[2], { turn = i * 40 })
		end
		f:put("signpost", 13, 48, { to = { { name(), f:at(46, 40) }, { name(), f:at(-34, -106) } } })
		f:put("notice-board", -13, r + 14, { face = { 0, 60 } })
		f:put("stall", 24, 50, { face = { 6, 54 }, goods = "bread", text = name() })
		cluster(f, -34, 40, { -10, 50 })
		cluster(f, 44, -2, { 30, 6 })
		cluster(f, -46, -6, { -30, 0 })
		group(f, 10, 13, 3)
		group(f, -25, 41, 2)
		f:put("chicken", 30, 8, {})
		f:put("chicken", 33, 11, {})
		f:put("cat", 6, 32, {})
		f:scatter("tree", { count = 26, r = 126, hole = 78, gap = 17, groups = 9, ways = 13 })
		f:scatter({ "bush", "rock", "bush" }, { count = 24, r = 118, hole = 40, gap = 7, groups = 9, ways = 4, slope = 0.8 })
		f:scatter("grass", { count = 22, r = 116, gap = 4, groups = 9, ways = 2, tall = false })
		return f:finish({
			spawn = { 8, 118 }, goal = { -30, 26, -96 }, aside = -9,
			views = { { "On the green", 5, 21, { -24, 15, -40 } }, { "At the well", -16, 18, { 40, 7, 0 } }, { "Down from the landmark", -22, -76, { 8, 2, 40 } } },
			above = { { 128, 92, 150 }, { -4, 6, -16 } },
		})
	end,
}

return Town

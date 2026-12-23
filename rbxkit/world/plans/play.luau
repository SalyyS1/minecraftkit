--!strict
-- @part world/plans/play | places made for playing: arena, stage with an audience, obby tower | needs world/plans/frame, world/plans/town
--
--   w:compose("arena", { r = 46, cover = 8 })
--   w:compose("obby-tower", { steps = 24 })     -- every jump is checked against what a body can reach
--
-- The jumps: walk speed 16, jump height 7.2. A gap of 5 studs on one level is easy, 7 hard, 8.7 the end; two studs up cost 0.7.

local Frame = require("./frame")
local Town = require("./town")

local Play: { [string]: any } = {}
local group = Town.group.make

local COMMON = { spawn = "false: no start here", views = "false: no cameras", backdrop = "false: no horizon" }
local function options(more: { [string]: string }): { [string]: string }
	local all = table.clone(COMMON)
	for key, value in more do
		all[key] = value
	end
	return all
end

-- ----------------------------------------------------------------------------------------------- arena

Play.arena = {
	say = "A round fighting ground with a wall, two rows of stone seats, four gates, banners, fires and cover in the middle.", size = { 170, 50, 200 },
	options = options({ r = "radius of the floor (44)", cover = "how many pieces of cover (8)", landmark = "what rises behind the far gate" }),
	make = function(w: any, o: any)
		local r = o.r or 44
		local f = Frame.new(w, o, r + 66)
		f:base({ hills = 1.4 })
		f:level(0, 0, r * 2 + 60, r * 2 + 60, 26)
		local id = f.style
		f:paved(0, 0, r, if id == "sunny" then { "path", "white" } elseif id == "neon" then { "walk", "accent2" } elseif id == "orbit" then { "floor", "accent" } else { "sand", "path" })
		-- behind the far gate stands the landmark
		local mark = o.landmark or ({ sunny = "giant-gumball", island = "lighthouse", hearth = "tower", lantern = "lantern-tree", neon = "sign-tower", orbit = "reactor" })[id] or "tower"
		f:put(mark, 0, -r - 46, { landmark = true, face = { 0, 0 }, high = if mark == "tower" then 44 else nil, wide = if mark == "tower" then 18 else nil, flag = if mark == "tower" then true else nil })
		-- the wall between the four gates: a low wall, and rows of seats behind it that rise
		local wall = ({ sunny = "base", island = "stone", hearth = "stone", lantern = "stone", neon = "wall", orbit = "wall" })[id]
		local seat = ({ sunny = "path", island = "plank", hearth = "stone", lantern = "plank", neon = "walk", orbit = "floor" })[id]
		local n = 24
		for i = 0, n - 1 do
			local a = (i + 0.5) * 360 / n
			local side = math.abs((a + 45) % 90 - 45) -- 0 in the middle of a gate
			if side > 14 then
				local t = math.rad(a)
				f:put("arena-seats", math.sin(t) * (r + 1), math.cos(t) * (r + 1), { lift = (i % 2) * 0.05, turn = a + 180, w = 2 * math.tan(math.pi / n) * (r + 1) + 0.4, far = 2 * math.tan(math.pi / n) * (r + 15), wall = wall, seat = seat })
			end
		end
		for i, a in { 0, 90, 180, 270 } do
			local t = math.rad(a)
			local x, z = math.sin(t) * (r + 3), math.cos(t) * (r + 3)
			if id == "orbit" then
				f:put("space-door", x, z, { turn = a, open = if i == 1 then 1 else 0.2 })
			else
				f:put(if id == "neon" or id == "sunny" then "finish" else "arch", x, z, { turn = a, folder = "Buildings", text = if id == "neon" or id == "sunny" then ({ "ARENA", "EAST", "NORTH", "WEST" })[i] else nil })
			end
			for _, s in { -1, 1 } do
				local b = t + s * 0.27
				f:put("banner", math.sin(b) * (r - 0.6), math.cos(b) * (r - 0.6), { turn = a + 180, high = 15, cloth = if i % 2 == 0 then "accent2" else "cloth" })
			end
		end
		-- fires or lamps between the gates
		for i = 0, 3 do
			local t = math.rad(45 + i * 90)
			f:put(if id == "neon" or id == "orbit" or id == "sunny" then "lamp" else "torch", math.sin(t) * (r - 2.4), math.cos(t) * (r - 2.4), { turn = 45 + i * 90 })
		end
		-- cover: turned so that nobody can look across the whole floor; the same time from both sides
		local count = o.cover or 8
		local kinds: any = ({ sunny = { "pillar", "crates", "toy-rock" }, neon = { "crates", "dumpster", "planter" }, orbit = { "cargo", "cargo", "grow-box" }, lantern = { "rock", "crates", "wood-pile" } })[id] or { "rock", "crates", "barrels" }
		for i = 1, count do
			local a = math.rad(i * 360 / count + 11)
			local far = if i % 2 == 0 then r * 0.36 else r * 0.66
			local kind = kinds[i % #kinds + 1]
			f:put(kind, math.sin(a) * far, math.cos(a) * far, { turn = i * 47, high = if kind == "pillar" then 9 else nil, w = if kind == "pillar" then 6 else nil })
		end
		f:path({ { 0, r + 62 }, { 4, r + 34 }, { 0, r + 4 } }, { width = 14 })
		for _, side in { -1, 1 } do
			f:put("lamp", side * 9.4, r + 30, { turn = 90 - side * 90 })
			f:put("lamp", side * 9.4, r + 52, { turn = 90 - side * 90 })
		end
		for i, a in { 40, 62, 118, 142, 220, 246, 300, 322 } do -- people on the seats
			local t = math.rad(a)
			local far = r + 6.6 + (i % 2) * 4.4
			f:put("person", math.sin(t) * far, math.cos(t) * far, { face = { 0, 0 }, pose = ({ "wave", "stand", "point", "hips" })[i % 4 + 1], y = f:height(0, 0) + 5.4 + (i % 2) * 2.4, seed = i })
		end
		f:scatter({ "tree", "tree", "bush" }, { count = 30, r = r + 62, hole = r + 26, gap = 10, groups = 9, ways = 5 })
		f:scatter({ "bush", "rock", "grass" }, { count = 26, r = r + 58, hole = r + 24, gap = 5, groups = 9, slope = 0.8 })
		return f:finish({
			spawn = { 0, r + 56 }, goal = { 0, 26, -r - 40 },
			views = { { "In the arena", 0, r - 12, { 0, 9, -r } }, { "Towards a gate", 5, 8, { r, 7, 2 } }, { "Between the cover", -r * 0.5, 4, { r, 5, -r * 0.4 } } },
			above = { { r * 1.7, 78, r * 2.1 }, { 0, 0, -6 } },
		})
	end,
}

-- ----------------------------------------------------------------------------------------------- stage

Play.stage = {
	say = "A stage with a roof of beams, lights, a screen and loudspeakers, and an audience on curved rows of benches.", size = { 150, 44, 180 },
	options = options({ text = "words on the screen", rows = "rows of benches (4)", people = "how many people sit there (9)" }),
	make = function(w: any, o: any)
		local f = Frame.new(w, o, 98)
		f:base({ hills = 1.6 })
		f:level(0, 4, 96, 110, 26)
		f:paved(0, 18, 38, nil, { up = 0.2 })
		f:put("show-stage", 0, -34, { landmark = true, turn = 0, text = o.text })
		local rows = o.rows or 4
		for row = 1, rows do
			local far = 30 + row * 8.4
			for i = -2, 2 do
				if i ~= 0 or row > 6 then
					local a = math.rad(i * (17 - row))
					f:put("bench", math.sin(a) * far, -34 + math.cos(a) * far, { face = { 0, -34 }, plain = row % 2 == 0 })
				end
			end
		end
		for i = 1, o.people or 9 do
			local row = (i - 1) % rows + 1
			local far = 30 + row * 8.4
			local side = if i % 2 == 0 then -1 else 1
			local a = math.rad(side * ((17 - row) * (if i > rows * 2 then 2 else 1) + ((i % 3) - 1) * 2.6))
			f:put("person", math.sin(a) * far, -34 + math.cos(a) * far, { face = { 0, -34 }, pose = "sit", seed = i, y = f:height(0, 10) + 0.12 })
		end
		f:put("person", -5, -30, { face = { -4, 20 }, pose = "wave", y = f:height(0, -34) + 4, hat = "band" })
		f:put("person", 7, -32, { face = { 0, 20 }, pose = "hold", y = f:height(0, -34) + 4, job = "vest" })
		f:path({ { 0, 92 }, { -4, 66 }, { 0, 38 }, { 0, -8 } }, { width = 11 })
		for i = 1, 4 do
			for _, side in { -1, 1 } do
				local a = math.rad(side * (38 + i * 9))
				local far = 26 + i * 9
				if i % 2 == 0 then
					f:put("lamp", math.sin(a) * far, -30 + math.cos(a) * far, { face = { 0, 0 } })
				end
			end
		end
		for _, side in { -1, 1 } do
			f:put(if f.style == "neon" then "food-stand" else "stall", side * 38, 34, { face = { 0, 30 }, goods = if side < 0 then "bread" else "toys" })
			f:hang("string-lights", { side * 21, 17, -28 }, { side * 38, 12, 22 }, { sag = 3 })
			f:put("banner", side * 9, 58, { face = { 0, 90 } })
		end
		f:hang("string-lights", { -38, 12, 22 }, { 38, 12, 22 }, { sag = 4 })
		group(f, 13, 54, 3)
		f:scatter({ "tree", "tree", "bush" }, { count = 34, r = 94, hole = 50, gap = 9, groups = 9, ways = 5, within = function(x: any, z: any)
			return math.abs(x) > 30 or z > 60 or z < -56
		end })
		f:scatter({ "bush", "grass" }, { count = 30, r = 90, hole = 44, gap = 4, groups = 10 })
		return f:finish({
			spawn = { 0, 86 }, goal = { 0, 14, -34 },
			views = { { "In the audience", 3, 22, { 0, 12, -34 } }, { "On the stage", 13, -34, { -10, 6, 30 } }, { "At the side", -44, 6, { 0, 10, -30 } } },
			above = { { 72, 62, 96 }, { 0, 0, -4 } },
		})
	end,
}

-- ----------------------------------------------------------------------------------------------- obby tower

-- How far a body reaches for a height difference (up is positive); from walk speed 16 and jump height 7.2.
local REACH = { { -10, 11 }, { -5, 10 }, { 0, 8.7 }, { 2, 8 }, { 4, 7.2 }, { 5, 6.7 }, { 6, 6.1 }, { 7, 5.1 } }
local function reach(up: number): number
	for i = 1, #REACH - 1 do
		local a, b = REACH[i], REACH[i + 1]
		if up <= b[1] then
			local t = math.clamp((up - a[1]) / (b[1] - a[1]), 0, 1)
			return a[2] + (b[2] - a[2]) * t
		end
	end
	return 0
end
Play.reach = { hidden = true, make = reach }

Play["obby-tower"] = {
	say = "A tower of platforms that winds up around striped columns: checkpoints, a spinner, a mover, a belt, a cushion, the goal on top.", size = { 120, 120, 150 },
	options = options({ steps = "how many platforms (26)", up = "studs that a normal step climbs (3)", r = "radius of the spiral (24)" }),
	make = function(w: any, o: any)
		local steps, up, r = o.steps or 26, o.up or 3, o.r or 24
		local f = Frame.new(w, o, 86)
		f:base({ hills = 1.2 })
		f:level(0, 0, r * 2 + 34, r * 2 + 34, 24)
		local ground = f:height(0, 0)
		local looks = { "accent", "accent2", "roof", "leaf3", "accent", "leaf2" }
		-- the platforms: angle and height grow, the gap is a share of what can be reached
		local list: { any } = {}
		local a, y = 26, ground + 2.2
		local size = 9
		local last: any = nil
		for i = 1, steps do
			local kind = if i == steps then "top" elseif i % 7 == 0 then "check" elseif i % 11 == 5 then "spinner" elseif i % 11 == 9 then "belt" elseif i % 9 == 4 then "mover" elseif i % 9 == 8 then "bounce" else "plain"
			local s = if kind == "check" or kind == "top" then 12 elseif kind == "spinner" then 17 elseif kind == "belt" then 10 else size * f.random:number(0.72, 1.05)
			local rise = if kind == "check" or kind == "spinner" or kind == "belt" then 1.2 else up * f.random:number(0.7, 1.25)
			if last then
				if last.kind == "bounce" then
					rise = 9.5
				end
				local gap = math.min(reach(rise), 8.7) * (if last.kind == "bounce" then 0.4 else 0.36 + 0.26 * i / steps)
				y += rise
				local far = last.s / 2 + s / 2 + gap
				a += math.deg(2 * math.asin(math.min(0.95, far / (2 * r))))
				last.gap, last.rise = gap, rise
			end
			local t = math.rad(a)
			local one = { kind = kind, x = math.sin(t) * r, z = math.cos(t) * r, y = y, a = a, s = s, look = looks[(i - 1) // 5 % #looks + 1] }
			table.insert(list, one)
			last = one
		end
		-- three columns carry it; higher ones shine through between the platforms
		local top = list[#list]
		for i = 1, 3 do
			local t = math.rad(i * 120 + 20)
			f:put("pillar", math.sin(t) * 7.4, math.cos(t) * 7.4, { w = 7 - i * 0.6, high = (top.y - ground) * (1.06 - i * 0.16), look = looks[i], y = ground - 0.4 })
		end
		f:put("pillar", 0, 0, { w = 6, high = top.y - ground - 1, look = "white", stripes = false, y = ground - 0.4, landmark = true, name = "Tower" })
		local check = 0
		for i, one in list do
			local face = one.a + 90 -- the way on
			local at = { y = one.y, turn = face }
			if one.kind == "check" then
				check += 1
				f.w:mark("Checkpoint", { x = select(1, f:at(one.x, one.z)), z = select(2, f:at(one.x, one.z)), y = one.y, turn = face + f.turn + 180, order = check, Order = check })
			elseif one.kind == "spinner" then
				f:put("spinner", one.x, one.z, { y = one.y, turn = face, r = one.s / 2, look = one.look, speed = 10 })
			elseif one.kind == "belt" then
				f:put("conveyor", one.x, one.z, { y = one.y, turn = face + 180, long = one.s, w = 7, speed = 8 })
			elseif one.kind == "mover" then
				local x, z = f:at(one.x, one.z)
				local t = math.rad(one.a + f.turn)
				f.w:mark("Mover", { x = x, z = z, y = one.y, turn = face + f.turn, w = 8.4, d = 8.4, to = { math.sin(t) * 7, 0, math.cos(t) * 7 }, time = 2.4 })
				one.s = 8.4
			elseif one.kind == "bounce" then
				f:put("bounce", one.x, one.z, { y = one.y - 1.4, turn = face, r = 4, power = 62 })
			elseif one.kind == "top" then
				f:put("platform", one.x * 0.5, one.z * 0.5, { y = one.y, turn = face, w = 26, look = "white", round = true })
				f.w:mark("Goal", { x = select(1, f:at(one.x * 0.4, one.z * 0.4)), z = select(2, f:at(one.x * 0.4, one.z * 0.4)), y = one.y, turn = face + f.turn, w = 12 })
			else
				at.w, at.d, at.look, at.studs = one.s, one.s * f.random:number(0.8, 1), one.look, i % 3 == 0
				at.turn = face + f.random:number(-9, 9)
				f:put("platform", one.x, one.z, at)
			end
			if one.kind == "plain" and i % 3 == 1 then
				local x, z = f:at(one.x, one.z)
				f.w:mark("Coin", { x = x, z = z, y = one.y, Value = 1 })
			end
		end
		-- a start arch, a way to it, things around the foot
		local first = list[1]
		f:path({ { 4, 82 }, { -4, 58 }, { first.x, first.z + 11 } }, { width = 13 })
		f:put("sign", first.x - 11, first.z + 12, { face = { first.x, 80 }, text = `{steps} JUMPS TO THE TOP` })
		f:put("banner", first.x + 9, first.z + 12, { face = { 0, 90 } })
		for i, p in { { -12, 70 }, { 12, 60 }, { -32, 30 }, { 36, 24 }, { 38, -28 }, { -36, -30 } } do
			f:put("lamp", p[1], p[2], { turn = i * 60 })
		end
		f:put("lava", 0, 0, { w = r * 1.1, d = r * 1.1, light = f.style == "neon" or f.style == "lantern" })
		group(f, -16, 48, 3)
		f:scatter({ "tree", "tree", "bush" }, { count = 26, r = 82, hole = 46, gap = 10, groups = 8, ways = 5 })
		f:scatter({ "bush", "rock", "grass" }, { count = 30, r = 80, hole = 40, gap = 5, groups = 10 })
		local result = f:finish({
			spawn = { 3, 76 }, goal = { 0, 40, 0 }, back = 16,
			views = { { "At the first jump", first.x - 3, first.z + 14, { 0, 24, 0 } }, { "Up along the tower", 34, 34, { 0, 60, 0 } } },
			above = { { 74, top.y + 18, 92 }, { 0, (top.y - ground) * 0.46, 0 } },
		})
		result.jumps = list
		return result
	end,
}

return Play

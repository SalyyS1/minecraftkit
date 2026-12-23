--!strict
-- @part world/plans/night | the corner of a big city, and a space station around its reactor | needs world/plans/frame, world/plans/town
--
--   w:compose("city-corner", { floors = 6 })
--   w:compose("station-ring")
--
-- Both are closed places: houses or walls stand on all sides, so nobody asks where the world ends.

local Frame = require("./frame")
local Town = require("./town")

local Night: { [string]: any } = {}
local group = Town.group.make

local COMMON = { spawn = "false: no start here", views = "false: no cameras", backdrop = "false: no horizon", landmark = "id of the piece that stands highest" }
local function options(more: { [string]: string }): { [string]: string }
	local all = table.clone(COMMON)
	for key, value in more do
		all[key] = value
	end
	return all
end

-- ----------------------------------------------------------------------------------------------- city corner

Night["city-corner"] = {
	say = "A crossing between tall houses: shops with neon, a noodle stand, cars, traffic lights, puddles, and a sign tower at the end of the street.", size = { 260, 150, 300 },
	options = options({ floors = "floors of the houses (3 to 7)", cars = "how many cars (5)", wet = "false: no puddles" }),
	make = function(w: any, o: any)
		local f = Frame.new(w, o, 128)
		f:base({ hills = 0, r = 152 })
		local road, walk, z0 = 26, 10, -10 -- the crossing lies at z0
		local half = road / 2
		f:level(0, 0, 250, 270, 20)
		local list = f.random:shuffle(w.style.names)
		local i = 0
		local function name(): string
			i += 1
			return list[(i - 1) % #list + 1]
		end
		f:put(o.landmark or "sign-tower", 0, -148, { landmark = true, turn = 0 })
		f:open({ 0, 112 }, { 0, -148 })
		-- roads: the ways along z keep their sidewalks up to the corner, the ways along x begin behind it
		local wide = { width = road, walk = walk, kind = "road", round = false }
		local bare = { width = road, walk = 0, kind = "road", round = false, lines = false, main = false }
		f:path({ { 0, 128 }, { 0, z0 + half } }, wide)
		f:path({ { 0, z0 - half }, { 0, -126 } }, wide)
		f:path({ { 0, z0 + half + 0.5 }, { 0, z0 - half - 0.5 } }, bare)
		for _, s in { -1, 1 } do
			f:path({ { s * (half - 0.4), z0 }, { s * (half + 1 + walk), z0 } }, bare)
			f:path({ { s * (half + 1 + walk), z0 }, { s * 128, z0 } }, wide)
		end
		for _, one in { { 0, z0 + half + 7, 0 }, { 0, z0 - half - 7, 0 }, { half + walk + 7, z0, 90 }, { -half - walk - 7, z0, 90 } } do
			f:put("crosswalk", one[1], one[2], { turn = one[3] })
		end
		-- houses: along the main street, and one more around each corner
		local off = half + 1 + walk + 12.2
		local function floors(): number
			return o.floors or f.random:whole(3, 7)
		end
		local tall = { "HOTEL", "KARAOKE", "ARCADE", "NOODLES", "CINEMA", "SUSHI" }
		for _, s in { -1, 1 } do
			for k = 0, 3 do
				f:put("city-block", s * off, z0 + 38.4 + k * 28.9, { face = { 0, z0 + 38.4 + k * 28.9 }, floors = floors(), sides = k == 0 or k == 3, text = name(), tall = if k % 2 == 0 then tall[(k + (if s > 0 then 1 else 3)) % 6 + 1] else nil, corner = if s > 0 then "left" else "right" })
			end
			for k = 0, 2 do
				f:put("city-block", s * off, z0 - 38.4 - k * 28.9, { face = { 0, z0 - 38.4 - k * 28.9 }, floors = floors() + 1, sides = k == 0, text = name(), tall = if k == 1 then tall[(if s > 0 then 5 else 2)] else nil })
			end
			for _, t in { -1, 1 } do
				for k = 0, 1 do
					f:put("city-block", s * (half + walk + 25.6 + 14.4 + k * 28.9), z0 + t * off, { face = { s * (half + walk + 40 + k * 28.9), z0 }, floors = floors(), sides = false, text = name() })
				end
			end
			-- the side streets end between two dark towers
			f:put("city-block", s * 146, z0, { face = { 0, z0 }, w = 40, floors = 8, back = true, text = name() })
		end
		-- corners: lights, a noodle stand, a stop, machines
		for k, one in { { -1, 1, 0 }, { 1, 1, 90 }, { 1, -1, 180 }, { -1, -1, 270 } } do
			f:put("traffic-light", one[1] * (half + 2.4), z0 + one[2] * (half + 2.4), { turn = one[3], on = if k % 2 == 0 then "green" else "red" })
		end
		f:put("food-stand", half + 7.4, z0 + half + 24, { face = { 0, z0 + half + 34 }, text = "NOODLE 88" })
		f:put("bus-stop", -half - 7.6, z0 + half + 44, { face = { 0, z0 + half + 44 } })
		for k = 0, 2 do
			f:put("vending", -half - walk + 0.6, z0 + half + 20 + k * 4.8, { face = { 0, z0 + half + 20 + k * 4.8 }, look = ({ "accent2", "accent", "white" })[k + 1], light = if k == 1 then nil else false })
		end
		f:put("arcade", half + walk - 1, z0 + half + 45, { face = { 0, z0 + half + 45 } })
		f:put("arcade", half + walk - 1, z0 + half + 49.4, { face = { 0, z0 + half + 49.4 }, look = "glow" })
		f:put("hydrant", -half - 3, z0 - half - 14, {})
		f:put("trash", -half - 8, z0 - half - 12, { face = { 0, 0 } })
		f:put("crates", half + 8, z0 - half - 26, {})
		f:put("dumpster", half + 7.6, z0 - half - 40, { face = { 0, z0 - half - 40 } })
		for k, z in { z0 + half + 14, z0 + half + 44, z0 + half + 70, z0 - half - 20, z0 - half - 50, z0 - half - 80 } do
			local s = if k % 2 == 0 then 1 else -1
			f:put("lamp", s * (half + 2.3), z, { turn = if s > 0 then 180 else 0 })
		end
		for k = 1, o.cars or 5 do
			local along = ({ 72, 92, 32, -52, -84, 108 })[(k - 1) % 6 + 1]
			local s = if k % 2 == 0 then 1 else -1
			f:put("car", s * 7.4, z0 + along, { turn = if s > 0 then 180 else 0, kind = ({ "car", "taxi", "van" })[k % 3 + 1], lights = k <= 3 })
		end
		if o.wet ~= false then
			for k = 1, 9 do
				local z = z0 + 104 - k * 22
				f:put("puddle", f.random:number(-10, 10), z, { s = f.random:number(6, 11) })
			end
			f:put("mist", 0, 40, { w = 60, rate = 3 })
			f:put("mist", 0, -80, { w = 60, rate = 3 })
		end
		-- lanterns and cables across the street
		for k, z in { 34 } do
			f:hang("string-lights", { -off + 12, 23 + (k % 2) * 6, z }, { off - 12, 25 - (k % 2) * 3, z - 5 }, { sag = 3.4, lanterns = true })
			f:hang("cables", { -off + 12, 38, z + 12 }, { off - 12, 34, z + 4 }, {})
		end
		group(f, half + 8, z0 + half + 36, 3)
		group(f, -half - 6, z0 + half + 8, 2)
		group(f, half + 6, z0 - half - 9, 2)
		f:put("person", -half - 6, z0 + half + 38, { face = { 0, z0 + half + 40 }, hair = "spikes" })
		return f:finish({
			spawn = { half + 2.6, 112 }, goal = { 0, 60, -140 }, aside = 17,
			views = { { "At the crossing", 4, z0 + half + 16, { -60, 16, z0 - 6 } }, { "At the noodle stand", 7, z0 + half + 42, { 19, 7, z0 + half + 22 } }, { "Back from the corner", 4, z0 - 34, { -16, 14, 50 } } },
			above = { { 62, 92, 96 }, { -8, 6, -30 } },
		})
	end,
}

-- ----------------------------------------------------------------------------------------------- station

Night["station-ring"] = {
	say = "A space station: an airlock, a corridor, the hall with the reactor under a glass roof, and around it a greenhouse, a hangar with a shuttle and the bridge.", size = { 260, 40, 260 },
	options = options({ alarm = "true: red lamps, for the second half of a round" }),
	make = function(w: any, o: any)
		local f = Frame.new(w, o, 150)
		local glow = if o.alarm then "danger" else nil
		if not w.light then
			w:mood(if o.alarm then "red-alert" else "orbit-night")
		end
		if f.alone then
			f.far = { { id = "planet", angle = 196 + f.turn, up = 74, r = 760 } }
		end
		-- the hall in the middle; the corridors fit against its outer wall
		local H, L = 60, 40 -- width of the hall, length of a corridor
		local edge = H / 2 + 1.2
		f:put("hall", 0, 0, { w = H, d = H, h = 24, doors = { "front", "back", "left", "right" }, ceiling = "glass", y = 0, name = "Reactor hall", glow = glow })
		f:put(o.landmark or "reactor", 0, 0, { landmark = true, high = 26, y = 0 })
		local rooms = {
			{ turn = 0, id = "Airlock", w = 26, d = 22, h = 13 },
			{ turn = 90, id = "Hangar", w = 54, d = 46, h = 22 },
			{ turn = 180, id = "Bridge", w = 44, d = 30, h = 16 },
			{ turn = -90, id = "Greenhouse", w = 44, d = 40, h = 17 },
		}
		local at: { [string]: { number } } = {}
		for i, room in rooms do
			local t = math.rad(room.turn)
			local dx, dz = math.sin(t), math.cos(t)
			local mid = edge + L / 2
			f:put("corridor", dx * mid, dz * mid, { turn = room.turn, long = L, windows = if i % 2 == 0 then "both" else "right", y = 0, glow = glow })
			local far = edge + L + 1.2 + room.d / 2
			at[room.id] = { dx * far, dz * far, room.turn }
			-- each room has its door towards the hall
			f:put("hall", dx * far, dz * far, {
				turn = room.turn + 180, w = room.w, d = room.d, h = room.h, doors = { "front" }, y = 0, name = room.id, glow = glow,
				windows = if room.id == "Bridge" then { "back", "left", "right" } elseif room.id == "Greenhouse" then { "back", "left" } elseif room.id == "Hangar" then { "back" } else nil,
				ceiling = if room.id == "Greenhouse" then "glass" else nil,
			})
			f:put("space-door", dx * (edge + L + 0.6), dz * (edge + L + 0.6), { turn = room.turn, y = 0, open = 0.86, text = string.upper(room.id) })
		end
		-- what a point (side, depth) of a room is on the map: depth 0 is its door, side runs to the right when one enters
		local function put(room: string, id: string, side: number, depth: number, more: any?)
			local one = at[room]
			local t = math.rad(one[3])
			local spec = rooms[({ Airlock = 1, Hangar = 2, Bridge = 3, Greenhouse = 4 })[room]]
			local far = depth - spec.d / 2
			local x = one[1] + math.sin(t) * far - math.cos(t) * side
			local z = one[2] + math.cos(t) * far + math.sin(t) * side
			local opts = if more then table.clone(more) else {}
			opts.turn = one[3] + 180 + (opts.turn or 0)
			opts.y = opts.y or 0
			f:put(id, x, z, opts)
		end
		-- hall: benches of light, plants under glass, boxes in two corners, desks at the pillars
		for i = 0, 3 do
			local t = math.rad(45 + i * 90)
			local x, z = math.sin(t) * 31, math.cos(t) * 31
			if i > 0 then -- the corner behind a new player stays free
				f:put("glass-tree", x * 0.98, z * 0.98, { y = 0 })
			end
			f:put("lamp", math.sin(t + 0.42) * 30, math.cos(t + 0.42) * 30, { y = 0, face = { 0, 0 }, look = glow })
			f:put("bench", math.sin(t - 0.4) * 26, math.cos(t - 0.4) * 26, { y = 0, face = { 0, 0 }, plain = true })
		end
		f:put("cargo", -26, 13, { y = 0 })
		f:put("console", 25.6, -14, { y = 0, face = { 0, -8 }, text = "CORE 98 %" })
		f:put("pipes", 28.6, 15, { y = 0, turn = -90 })
		f:put("pipes", -28.6, -15, { y = 0, turn = 90 })
		-- airlock: where players arrive
		put("Airlock", "cargo", -9, 6, {})
		put("Airlock", "grow-box", 9, 7, { turn = -90 })
		put("Airlock", "pipes", 0, 20.6, {})
		-- bridge: desks in a half circle before the window with the planet
		for i = -1, 1 do
			put("Bridge", "console", i * 12, 21 - math.abs(i) * 3, { turn = 180 + i * 24, text = ({ "HELM", "ALL SYSTEMS CALM", "RADIO" })[i + 2] })
		end
		put("Bridge", "holo-table", 0, 10, {})
		put("Bridge", "lamp", -18, 5, { look = glow })
		put("Bridge", "lamp", 18, 5, { look = glow })
		-- greenhouse: rows of green, trees under glass
		for row = 0, 2 do
			for i = -1, 1 do
				if not (row == 0 and i == 0) then
					put("Greenhouse", "grow-box", i * 13, 11 + row * 9.4, { light = if (row + i) % 2 == 0 then nil else false })
				end
			end
		end
		put("Greenhouse", "glass-tree", -17, 5, {})
		put("Greenhouse", "glass-tree", 17, 5, {})
		put("Greenhouse", "table", 0, 11, { chairs = 2 })
		-- hangar: the shuttle, boxes in groups, a dish that waits for its place
		put("Hangar", "shuttle", 0, 25, {})
		put("Hangar", "cargo", -21, 9, {})
		put("Hangar", "cargo", -20, 18, {})
		put("Hangar", "cargo", 21, 30, {})
		put("Hangar", "workbench", 20, 5, { turn = -40 })
		put("Hangar", "antenna", 21, 41, { scale = 0.6 })
		put("Hangar", "lamp", -22, 38, { look = glow })
		-- people: two at the core, one at each desk, one who comes towards the door
		f:put("person", -15, 15, { y = 0, face = { 0, 0 }, job = "suit", pose = "talk", hat = "none" })
		f:put("person", -18, 12, { y = 0, face = { -13, 16 }, job = "suit", pose = "hips", hat = "none" })
		f:put("person", -23, -6, { y = 0, face = { 10, 10 }, job = "suit", pose = "wave", hat = "none" })
		put("Bridge", "person", -7, 14, { turn = 170, job = "suit", hat = "helmet" })
		put("Greenhouse", "person", 6, 15, { turn = 60, job = "apron", pose = "hold", item = "box" })
		put("Hangar", "person", -12, 12, { turn = 140, job = "suit", pose = "point", hat = "helmet" })
		-- outside: the hull goes on, so that the windows show more than stars
		for i, p in { { 78, 78, 40 }, { -84, 70, 52 }, { -76, -86, 34 }, { 88, -84, 46 } } do
			f:put("platform", p[1], p[2], { y = -10 - i * 2, w = p[3], d = p[3] * 0.7, turn = i * 20, look = "wall", studs = false, thick = 6 })
			f:put("antenna", p[1], p[2], { y = -10 - i * 2, scale = 1.3 })
		end
		local mid = at.Airlock
		return f:finish({
			spawn = { 13, 16 }, goal = { -3, 13, -6 }, y = 0, back = 12, aside = -17, -- players start where all ways meet, in front of the brightest thing
			views = { { "Through the corridor", 1, 52, { 0, 10, 0 }, 12 }, { "On the bridge", at.Bridge[1] + 9, at.Bridge[2] + 10, { -8, 9, at.Bridge[2] - 20 }, 4 }, { "In the greenhouse", at.Greenhouse[1] + 14, 5, { at.Greenhouse[1] - 14, 4, -4 }, 5 }, { "In the hangar", at.Hangar[1] - 16, 12, { at.Hangar[1] + 6, 6, -4 }, 5 } },
			above = { { 96, 96, 118 }, { 0, 0, -4 } },
		})
	end,
}

return Night

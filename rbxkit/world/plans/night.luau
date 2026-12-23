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

Night["night-lane"] = {
	say = "A wet square before the gate of a market lane: an open noodle bar, an arcade, shops with something in every window, lanterns, and a sign tower above the end.", size = { 170, 150, 280 },
	options = options({ text = "the words on the gate (NIGHT MARKET)", wet = "false: a dry street", people = "false: nobody there", rain = "false: no steam" }),
	make = function(w: any, o: any)
		local f = Frame.new(w, o, 112)
		local random = f.random
		f:base({ holes = true, r = 150 })
		local list = random:shuffle({ "FERN & FOG", "SUGAR MOTH", "RADIO KID", "KARAOKE", "PAPER CRANE", "RAMEN BAR", "OPEN LATE", "SEVEN SOCKS", "DEAR MOON", "TIN ROBOT" })
		local i = 0
		local function name(): string
			i += 1
			return list[(i - 1) % #list + 1]
		end
		-- the floor: a square of 52 and a lane of 26 behind it; the rest is dry ground below the houses
		local function floor(x0: number, x1: number, z0: number, z1: number, wet: boolean)
			local x, z = f:at((x0 + x1) / 2, (z0 + z1) / 2)
			if wet and o.wet ~= false then
				w:wet({ x = x, z = z, w = x1 - x0, d = z1 - z0, turn = f.turn })
			else
				w:plate({ x = x, z = z, turn = f.turn, size = { x1 - x0, z1 - z0 }, pattern = "plain", looks = { "path" }, name = "Ground" })
			end
		end
		floor(-22, 26, 34, 96, true)
		floor(-13, 13, -104, 34, true)
		floor(-130, -22, 34, 150, false)
		floor(26, 130, 34, 150, false)
		floor(-22, 26, 96, 150, false)
		floor(-130, -13, -104, 34, false)
		floor(13, 130, -104, 34, false)
		floor(-130, 130, -220, -104, false)
		-- a raised step along the shops of the lane
		for _, s in { -1, 1 } do
			local ax, az = f:at(s * 14.1, -35)
			w:plate({ x = ax, z = az, y = 0.5, turn = f.turn, size = { 2.44, 138.2 }, thick = 0.94, pattern = "plain", looks = { "curb" }, name = "Step" })
		end

		local points = f:points({ { 5, 72 }, { 1, 40 }, { 0, 20 }, { 0, -100 } }) -- where one walks: nothing is laid there, but things keep out of it
		table.insert(w.ways, { way = Frame.way(points), points = points, width = 9, kind = "wet", main = true, kerb = false })

		f:put(o.landmark or "sign-tower", -8, -166, { landmark = true, turn = 4 })
		f:open({ 5, 69 }, { -8, -166 })

		-- the square: noodles on the left, games on the right, both seen at an angle by those who arrive
		f:put("city-block", -34.2, 48, { turn = 90, w = 26, floors = 3, kind = "noodles", text = "NOODLE 88", loud = false, awning = false, entry = "left", sides = false, roof = "tank" })
		f:put("city-block", 38.2, 48, { turn = -90, w = 26, floors = 4, kind = "games", text = "ARCADE", loud = true, look = "glow2", awning = false, entry = "right", sides = false, roof = "antenna" })
		-- their neighbours step back and stay dark, so that nothing bright is cut off at the edge of the first picture
		f:put("city-block", -42, 80, { turn = 90, w = 36, floors = 4, shop = false, sides = false, roof = "boxes" })
		f:put("city-block", 46, 80, { turn = -90, w = 36, floors = 3, shop = false, sides = false, roof = "garden" })
		f:put("city-block", -16, 118, { turn = 180, w = 34, floors = 4, kind = "laundry", text = "BLUE MOON WASH", sides = false })
		f:put("city-block", 20, 118, { turn = 180, w = 34, floors = 3, kind = "books", text = "TAPE & VINYL", sides = false })
		-- the mouth of the lane
		f:put("city-block", -30.7, 21.8, { turn = 0, w = 30, floors = 5, kind = "books", text = name(), loud = false, awning = true, entry = "left", tall = "HOTEL", corner = "right", look = "glow" })
		f:put("city-block", 30.7, 21.8, { turn = 0, w = 30, floors = 4, kind = "plants", text = name(), loud = false, awning = true, entry = "right" })
		f:put("bowl-sign", -19.4, 41.6, { turn = 70, scale = 0.82, y = f:height(0, 60) + 13.4 })
		f:put("street-gate", 0, 28, { w = 27.4, text = o.text })
		-- the lane: small shops, no two alike side by side, the floors above them dark
		local kinds = { "sweets", "radios", "noodles", "laundry", "books", "games", "plants", "radios" }
		for k = 0, 3 do
			for _, s in { -1, 1 } do
				local z = -3.4 - k * 26.6
				local n = k * 2 + (if s > 0 then 2 else 1)
				f:put("city-block", s * 27.4, z, { turn = -90 * s, w = 26, floors = 3 + (n * 3) % 4, kind = kinds[n], text = name(), awning = n % 3 == 1, loud = n == 4, look = "glow2", sides = false, tall = if n == 5 then "KARAOKE" else nil, corner = "left" })
			end
		end
		f:put("city-block", 0, -117, { turn = 0, w = 34, floors = 2, kind = "sweets", text = "LUCKY FOX", loud = true, look = "glow", awning = true, sides = false, roof = "boxes" })

		-- over the lane: paper lanterns, warm like the shops, and cables between them
		for k, z in { 10, -18, -44, -70 } do
			f:hang("string-lights", { -15, 19 + (k % 2) * 2, z }, { 15, 20 - (k % 2) * 2, z - 5 }, { sag = 3, lanterns = true, look = "flame", gap = 5 })
		end
		f:hang("cables", { -22, 27, 44 }, { 23.4, 22.6, 38 }, { sag = 3 })
		f:hang("cables", { 23.4, 22.6, 38 }, { 15.4, 26, -20 }, { sag = 2 })
		f:put("cable-pole", 23.4, 38, { turn = -120 })
		f:put("cable-pole", 24.4, 74, { turn = -80, arm = 8 })
		f:put("cable-pole", -20, 67, { turn = 60, arm = 6 })
		-- small things stand in groups of two or three at the walls
		for k = 0, 1 do
			f:put("vending", -14.4, 16 - k * 4.8, { turn = 90, look = if k == 0 then "accent2" else "accent", light = if k == 0 then nil else false, y = 0.5 + f:height(0, 0) })
		end
		f:put("scooter", 13, 20, { turn = 160 })
		f:put("scooter", 12.6, 14, { turn = 172, look = "gold", box = false })
		f:put("scooter", 20.6, 54, { turn = 200 })
		f:put("crates", -17, 73, { turn = 20 })
		f:put("trash", -17, 36.8, {})
		f:put("planter", 18, 37, {})
		f:put("bench", -2, 88, { turn = 180 })
		f:put("trash", 12, -44, { turn = -90 })
		f:put("crates", -10.4, -60, { turn = 80 })
		f:put("vending", 14.2, -91.4, { turn = -90, look = "gold", light = false, y = 0.5 + f:height(0, 0) })
		if o.people ~= false then
			f:put("person", -27.4, 46, { turn = 90, pose = "work", job = "apron", hat = "band", body = "soft", lift = 0.4, name = "Cook" })
			f:put("person", -17.8, 43.4, { turn = -90, pose = "hold", hat = "none", hair = "long", job = "none" })
			f:put("person", -17.6, 51.8, { turn = -80, pose = "talk", hat = "cap", job = "vest" })
			f:put("person", -12, 50.4, { turn = -100, pose = "stand", hat = "wool" })
			f:put("person", 12.6, 50, { turn = -30, pose = "point", hat = "cap", job = "none" })
			f:put("person", 15.6, 47, { turn = -60, pose = "hips", hair = "bun", hat = "none" })
			f:put("person", -6.4, -4, { turn = 180, pose = "walk", item = "box", hat = "none" })
			f:put("person", -5, -26, { turn = 8, pose = "walk", hat = "wool" })
			f:put("person", 6, -52, { turn = -70, pose = "stand", hat = "none", item = "tablet" })
			f:put("cat", -15, 58.4, { turn = -60, fur = "dark" })
		end
		if o.rain ~= false then
			f:put("mist", 0, -40, { w = 40, rate = 2, color = "8A78B0", thick = 0.16 })
			f:put("mist", 0, -86, { w = 40, rate = 2, color = "8A78B0", thick = 0.2 })
		end
		return f:finish({
			spawn = { 5, 69 }, goal = { -5, 26, -60 }, aside = 0,
			views = { { "At the noodle bar", -8, 60, { -30, 6, 46 }, 10 }, { "Under the lanterns", 2, -4, { -6, 10, -90 }, 12 }, { "Back to the square", -2, -46, { 3, 12, 60 }, 12 } },
			above = { { 58, 92, 118 }, { -4, 6, -10 } },
		})
	end,
}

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
				f:put("city-block", s * off, z0 + 38.4 + k * 28.9, { face = { 0, z0 + 38.4 + k * 28.9 }, floors = floors(), sides = k == 0 or k == 3, shop = if k == 3 then false else nil, text = name(), tall = if k % 2 == 0 then tall[(k + (if s > 0 then 1 else 3)) % 6 + 1] else nil, corner = if s > 0 then "left" else "right" })
			end
			for k = 0, 2 do
				f:put("city-block", s * off, z0 - 38.4 - k * 28.9, { face = { 0, z0 - 38.4 - k * 28.9 }, floors = floors(), sides = k == 0, text = name(), tall = if k == 1 then tall[(if s > 0 then 5 else 2)] else nil })
			end
			for _, t in { -1, 1 } do
				for k = 0, 1 do
					f:put("city-block", s * (half + walk + 25.6 + 14.4 + k * 28.9), z0 + t * off, { face = { s * (half + walk + 40 + k * 28.9), z0 }, floors = floors(), sides = false, text = name(), shop = if k == 1 then false else nil })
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

Night["orbit-garden"] = {
	say = "The round heart of a station: a gallery that looks down on a court with an old tree under a ring of light, large windows to a planet, and rooms all around in which people work.", size = { 140, 40, 140 },
	options = options({ alarm = "true: red lamps, for the second half of a round", people = "false: nobody there", plain = "true: fewer rooms and people, for cheap phones" }),
	make = function(w: any, o: any)
		local f = Frame.new(w, o, 78)
		local glow = if o.alarm then "danger" else nil
		if not w.light then
			w:mood(if o.alarm then "red-alert" else "orbit-night")
		end
		if f.alone then
			f.far = { { id = "planet", angle = 194 + f.turn, up = 24, r = 760, s = 420, look = "#F2B183" } }
		end
		local R, N, UP = 52, 20, 5 -- radius of the walls, parts of the ring, height of the gallery over the court
		local wide = 2 * R * math.tan(math.rad(180 / N))
		local inner = 34
		local function on(i: number, r: number): (number, number, number) -- part i of the ring: 0 is behind the visitor, 5 on the right hand, 10 straight ahead
			local a = i * 360 / N
			return math.sin(math.rad(a)) * r, math.cos(math.rad(a)) * r, a
		end
		-- floors: the court, a step around it, the gallery out of parts that lie over each other in one colour
		local cx, cz = f:at(0, 0)
		w:plate({ x = cx, z = cz, y = 0, round = true, size = { inner * 2 + 3, inner * 2 + 3 }, thick = 3, pattern = "plain", looks = { "floor" }, name = "Court", rim = false })
		w:plate({ x = cx, z = cz, y = 0.06, round = true, size = { 40, 40 }, thick = 0.5, pattern = "plain", looks = { "walk" }, name = "Court", rim = false })
		for i = 0, N - 1 do
			local x, z, a = on(i, (R + inner) / 2 + 1)
			local wx, wz = f:at(x, z)
			w:plate({ x = wx, z = wz, y = UP - (i % 2) * 0.04, turn = f.turn + a, size = { wide + 0.7, R - inner + 2.4 }, thick = 5.6, pattern = "plain", looks = { "path" }, name = "Gallery" })
		end
		for i = 0, N - 1 do -- joints of the court: calm lines that point at the tree
			local x, z, a = on(i + 0.5, 27)
			f:put("deck-line", x, z, { turn = a, y = 0, long = 14 })
			x, z = on(i + 0.5, 43.4)
			f:put("deck-line", x, z, { turn = a, y = UP, long = 16.4 })
		end
		-- the ring of rooms
		local kinds: { [number]: any } = {
			[0] = { "shell-door", text = "AIRLOCK" }, [1] = { "shell-wall", kind = "lockers" }, [2] = { "shell-door", text = "CABINS 1-20" }, [3] = { "shell-wall", kind = "stripe" }, [4] = { "shell-bay", kind = "supply", text = "SUPPLY" },
			[5] = { "shell-wall", kind = "screen" }, [6] = { "shell-bay", kind = "workshop", text = "WORKSHOP" }, [7] = { "shell-wall", kind = "vent" }, [13] = { "shell-wall", kind = "stripe" },
			[14] = { "shell-bay", kind = "hydro", text = "GREEN ROOM" }, [15] = { "shell-door", text = "BRIDGE", open = 0.7 }, [16] = { "shell-bay", kind = "medical", text = "DOCTOR" }, [17] = { "shell-wall", kind = "screen", text = "NEXT SHUTTLE\n14:20  GATE 2" }, [18] = { "shell-door", text = "CABINS 21-40" }, [19] = { "shell-wall", kind = "lockers" },
		}
		for i = 0, N - 1 do
			local x, z, a = on(i, R)
			local own = kinds[i] or { "shell-window" }
			local opts: any = { turn = a + 180, w = wide, y = UP, light = i % 3 == 0 or nil }
			for key, value in own do
				if key ~= 1 then
					opts[key] = value
				end
			end
			f:put(own[1], x, z, opts)
		end
		f:put("ring-roof", 0, 0, { y = UP + 13.6, r = R - 2.6, inner = 23, up = 17, n = N })
		f:put("light-ring", 0, 0, { y = UP + 28, r = 23.4, n = N, look = glow, lights = 8, range = 44 })
		-- the edge of the gallery: low walls, green in every second; four stairs lead down
		local stairs = { [0] = true, [5] = true, [10] = true, [15] = true }
		for i = 0, N - 1 do
			local x, z, a = on(i, inner + 1)
			if stairs[i] then
				for s = 1, 6 do
					local far = inner + 0.6 - s * 1.7
					local sx, sz = on(i, far)
					local wx, wz = f:at(sx, sz)
					w:plate({ x = wx, z = wz, y = UP - s * UP / 7, turn = f.turn + a, size = { 9, 1.8 }, thick = UP - s * UP / 7 + 0.4, pattern = "plain", looks = { "walk" }, name = "Stair" })
				end
			else
				f:put("low-wall", x, z, { turn = a, w = 2 * (inner + 1) * math.tan(math.rad(180 / N)) + 0.3, y = UP, plants = i % 3 == 0, stripe = i % 3 ~= 0 })
			end
		end

		f:put(o.landmark or "garden-tree", 0, 0, { landmark = true, y = 0.1, high = if o.landmark then nil else 31 })
		f:open({ 0, 44 }, { 0, 0 })
		local points = f:points({ { 0, 44 }, { 0, 24 }, { 15, 12 }, { 16, -14 }, { 0, -24 }, { 0, -44 } }) -- where one walks: down, around the tree, up to the windows
		table.insert(w.ways, { way = Frame.way(points), points = points, width = 8, kind = "deck", main = false, kerb = false })
		w:put("fireflies", { x = cx, z = cz, y = 14, w = 26, h = 14, rate = 4 })
		-- the court: desks, a map one can walk around, boxes that wait
		f:put("holo-table", -19, 8, { y = 0 })
		f:put("console", 21.6, -4, { y = 0, face = { 34, -10 }, text = "WATER 82 %" })
		f:put("cargo", 20, 15, { y = 0, turn = 40 })
		f:put("bench", -8, -20.4, { y = 0, face = { 0, 0 }, plain = true })
		f:put("bench", 10, 20.4, { y = 0, face = { 0, 0 }, plain = true })
		-- the gallery: desks before the windows, a rover on its round, small helpers
		local gx, gz = on(8.4, 45)
		f:put("console", gx, gz, { y = UP, face = { gx * 2, gz * 2 }, text = "ORBIT 412 KM" })
		gx, gz = on(12, 45)
		f:put("bench", gx, gz, { y = UP, face = { gx * 2, gz * 2 }, plain = true })
		gx, gz = on(3, 44)
		f:put("service-bot", gx, gz, { y = UP, face = { 0, 10 }, tray = true })
		f:put("service-bot", -11, 17, { y = 0, face = { 4, 30 } })
		gx, gz = on(17.2, 47)
		f:put("cargo", gx, gz, { y = UP, turn = 70 })
		if o.people ~= false then
			local suit = { job = "suit", hat = "none", y = UP }
			local function crew(i: number, r: number, face: { number }, more: any)
				local x, z = on(i, r)
				local own = table.clone(suit)
				own.face = face
				for key, value in more do
					own[key] = value
				end
				f:put("person", x, z, own)
			end
			local wx, wz = on(6.12, 55.6)
			crew(6.28, 56.4, { wx, wz }, { pose = "work", hat = "helmet", name = "Mechanic" })
			crew(4, 53.4, { 0, 0 }, { pose = "talk", job = "vest", hat = "cap" })
			crew(3.9, 46.6, { 80, 24 }, { pose = "hold", item = "tablet" })
			crew(14, 57, { -90, -40 }, { pose = "work", job = "apron", hat = "none", hair = "bun" })
			crew(16.1, 55, { -60, 20 }, { pose = "work", job = "none", shirt = "white", hair = "long" })
			crew(8.3, 41.6, { 60, -70 }, { pose = "work", hair = "bun" })
			crew(11.3, 40.4, { -8, 0 }, { pose = "talk", job = "vest" })
			crew(11.6, 42.6, { -14, -36 }, { pose = "hips" })
			crew(17.9, 45, { -30, -4 }, { pose = "point", hat = "none" })
			f:put("person", -15.6, 11.4, { y = 0, face = { -19, 8 }, pose = "point", job = "suit", hat = "none" })
			f:put("person", -20.8, 4, { y = 0, face = { -19, 8 }, pose = "hips", job = "vest", hat = "cap" })
			f:put("person", 15.6, 19, { y = 0, face = { 4, 30 }, pose = "carry", item = "box", job = "suit", hat = "helmet" })
			f:put("person", 18.8, -4.4, { y = 0, face = { 40, -8 }, pose = "work", job = "suit", hat = "none" })
		end
		return f:finish({
			spawn = { 2, 38.6 }, goal = { -5, 14, 0 }, y = UP, back = 12, aside = 0,
			views = { { "In the court", -6, 26, { 10, 9, -30 }, 9 }, { "At the workshop", 40, -2, { 53, 3, -18 }, 9 }, { "Before the windows", 6, -36, { -14, 14, -90 }, 10 }, { "Back over the garden", -14, -38, { 8, 6, 40 }, 8 } },
			above = { { 40, 30, 40 }, { -6, 4, -12 } },
		})
	end,
}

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

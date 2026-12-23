--!strict
-- @part world/pieces/far | what stands behind the world: hills, peaks, islands, woods, a skyline, clouds, a planet | needs world/pen
--
-- A place looks endless when three layers lie behind each other: near things, the edge of the land, and shapes that
-- fade into the air. These are the last layer. Put one in the middle of the world: w:put("backdrop", { r = 420 }).
-- Every shape is solid and in the colour of the air, each row paler than the one before: nobody looks through a mountain.
-- They never collide, throw no shadow, and stay loaded (Persistent), so that streaming does not cut the horizon.
-- r = distance of the first row; from and to = angles in degrees when only one side needs it (0 = +z, 90 = +x).

local roblox: any = require("@lune/roblox")
local Plants: any = require("./plants")
local Shape = require("../base/shape")
local Enum = roblox.Enum :: any

local Far: { [string]: any } = {}

local QUIET = { pass = true, CastShadow = false }
local function quiet(more: any): any
	local all = table.clone(QUIET)
	for key, value in more or {} do
		all[key] = value
	end
	return all
end

local function stay(pen: any)
	pen.model.ModelStreamingMode = Enum.ModelStreamingMode.Persistent
end

local OPTIONS = { r = "distance of the first row (420)", from = "first angle (0)", to = "last angle (360)", y = "height of its foot", n = "how many in the first row", gap = "{ angle, width }: leave this direction open" }
local function options(more: { [string]: string }?): { [string]: string }
	local all = table.clone(OPTIONS)
	for key, value in more or {} do
		all[key] = value
	end
	return all
end

-- Calls draw(pen that looks to the middle, number) for n places on a circle.
local function around(pen: any, o: any, r: number, n: number, shift: number, draw: (any, number) -> ())
	local from, to = o.from or 0, o.to or 360
	for i = 1, n do
		local a = from + (to - from) * ((i - 0.5) + shift) / n
		local open = o.gap and math.abs((a - o.gap[1] + 540) % 360 - 180) < o.gap[2] / 2
		if not open then
			local t = math.rad(a)
			draw(pen:at(math.sin(t) * r, 0, math.cos(t) * r, a + 180), i)
		end
	end
end

-- A mountain as one flat shape. y of its foot, its width and height.
local function peak(p: any, w: number, h: number, y: number, look: string, more: any?)
	p:form("mountain", w, h, w * p.random:number(0.7, 0.9), 0, y + h / 2, 0, look, quiet(more or { name = "Hill", ry = p.random:number(0, 360) }))
end

Far["toy-hills"] = {
	say = "Round green hills in two rows and solid clouds: the horizon of a toy world.", size = { 1200, 200, 1200 }, folder = "Ground", air = true, options = options({ clouds = "how many clouds (7)", high = "height of the hills (90)", floor = "false: no pale floor under the hills" }),
	make = function(pen: any, o: any)
		stay(pen)
		local random = pen.random
		local r, high = o.r or 420, o.high or 90
		if o.floor ~= false then -- a pale floor from which the hills rise; from above it reads as mist
			pen:pole(3, r * 3.4, 0, -6, 0, "far+", quiet({ name = "Mist" }))
		end
		around(pen, o, r * 1.4, 12, 0, function(p: any)
			peak(p, high * random:number(3.4, 4.6), high * random:number(1.2, 1.8), -12, "far~")
		end)
		around(pen, o, r, 15, 0.4, function(p: any, i: any)
			peak(p, high * random:number(2.2, 3), high * random:number(0.7, 1.05), -10, if i % 2 == 0 then "grass2-" else "grass-")
		end)
		Far.clouds.make(pen, { n = o.clouds or 7, r = r * 0.9, high = high * 1.9 })
	end,
}

Far.bowl = {
	say = "A ring of cliffs with a grass lid, trees on top and hills behind: closes a place on all sides. Stands on the ground around it.", size = { 400, 80, 400 }, folder = "Ground", air = true,
	options = options({ high = "height of the cliffs (44)", look = "rock of the cliffs (cliff)", lid = "look of the lid (grass)", trees = "false: none on top", hills = "false: no hills behind" }),
	make = function(pen: any, o: any)
		local random = pen.random
		local r, high = o.r or 130, o.high or 44
		local look, lid = o.look or "cliff", o.lid or "grass"
		local n = o.n or math.floor(r * 2 * math.pi / 34)
		around(pen, o, r + 14, n, 0, function(p: any, i: any)
			local w, h = random:number(44, 54), high * (if i % 3 == 0 then random:number(1.12, 1.3) elseif i % 3 == 1 then random:number(0.7, 0.86) else random:number(0.92, 1.06))
			local back = random:number(-5, 6)
			p:form("cliff", w, h + 6, 40, 0, h / 2 - 3, -back, look .. "~", { name = "Cliff", ry = random:whole(0, 1) * 180 + random:number(-9, 9) })
			p:form("clump", w * 1.12, 10, 46, 0, h - 0.4, -back, lid, { pass = true, name = "Turf", ry = random:number(0, 360) })
			-- a lower step in front of every second one breaks the wall
			if i % 2 == 0 then
				local s, x = random:number(16, 24), random:number(-14, 14)
				p:form("cliff", s, h * 0.42, s, x, h * 0.21 - 1.4, 20 - back, look .. "~-", { name = "Cliff", ry = random:number(0, 360) })
				p:form("clump", s * 1.15, 5, s * 1.15, x, h * 0.42 - 0.8, 20 - back, lid .. "-", { pass = true, name = "Turf" })
			end
			if o.trees ~= false and i % 3 ~= 2 then
				local q = p:at(random:number(-12, 12), h + 2.4, -back - random:number(2, 9)):sized(random:number(0.9, 1.25))
				if i % 2 == 0 then
					Plants.broad.make(q, { h = 24, w = 21, leaf = "leaf", thick = 3.4 })
				else
					Plants.fir.make(q, { high = 28, tiers = 3, leaf = "leaf-" })
				end
			end
		end)
		for _, part in pen.model:GetDescendants() do -- a ring of cliffs would lay the whole place in shade
			if part:IsA("BasePart") then
				part.CastShadow = false
			end
		end
		if o.hills ~= false then
			around(pen, o, r + 130, 11, 0.3, function(p: any)
				peak(p, random:number(170, 220), high * random:number(2.1, 2.7), -8, "leaf-~")
			end)
			around(pen, o, r + 330, 13, 0, function(p: any)
				peak(p, random:number(260, 340), high * random:number(3.4, 4.6), -8, "far~")
			end)
		end
	end,
}

Far.clouds = {
	say = "Solid clouds that hang over the world.", size = { 800, 60, 800 }, folder = "Ground", air = true, options = options({ n = "how many (7)", high = "height over the ground (170)", s = "size (1)" }),
	make = function(pen: any, o: any)
		stay(pen)
		local random = pen.random
		local n = o.n or 7
		for i = 1, n do
			local a = math.rad(i * 360 / n + random:number(-14, 14))
			local r = (o.r or 380) * random:number(0.8, 1.15)
			local p = pen:at(math.sin(a) * r, (o.high or 170) * random:number(0.85, 1.25), math.cos(a) * r, math.deg(a) + 180):sized((o.s or 1) * random:number(0.7, 1.25))
			p:form("cloud", 128, 34, 50, 0, 0, 0, "cloud", quiet({ name = "Cloud", ry = random:number(-14, 14) }))
		end
	end,
}

Far["far-peaks"] = {
	say = "Two rows of mountains, each paler than the one before it.", size = { 1600, 300, 1600 }, folder = "Ground", air = true, options = options({ high = "height of the near row (150)", snow = "true: snow on the near ones" }),
	make = function(pen: any, o: any)
		stay(pen)
		local random = pen.random
		local r, high = o.r or 460, o.high or 150
		around(pen, o, r * 1.55, o.n or 11, 0.5, function(p: any)
			peak(p, high * random:number(3.2, 4.2), high * random:number(1.7, 2.3), -30, "far~+")
		end)
		around(pen, o, r, o.n or 13, 0, function(p: any)
			local w, h = high * random:number(2, 2.8), high * random:number(0.8, 1.3)
			local turn = random:number(0, 360)
			peak(p, w, h, -20, "far~", { ry = turn, name = "Hill" })
			if o.snow == true and h > high then
				p:form("mountain", w * 0.36, h * 0.36, w * 0.3, 0, h * 0.82 - 16, 0, "snow", quiet({ ry = turn, name = "Snow" }))
			end
		end)
	end,
}

Far["far-islands"] = {
	say = "Islands far out on the sea as flat shapes in the colour of the air, one with a tower.", size = { 1400, 90, 1400 }, folder = "Ground", air = true, options = options({ high = "height of the largest (60)" }),
	make = function(pen: any, o: any)
		stay(pen)
		local random = pen.random
		local r, high = o.r or 460, o.high or 60
		around(pen, o, r * 1.6, 7, 0.4, function(p: any)
			peak(p, high * random:number(5, 7.5), high * random:number(1.3, 2), -8, "far~+")
		end)
		around(pen, o, r, o.n or 6, 0, function(p: any, i: any)
			local s = high * random:number(0.7, 1.05)
			local q = p:at(random:number(-60, 60), 0, random:number(-90, 60))
			peak(q, s * 4.4, s, -5, "far~")
			peak(q:at(s * 1.7, 0, 0), s * 2.6, s * 0.55, -4, "far~")
			if i % 3 == 1 then
				q:pole(s * 0.9, s * 0.16, -s * 1.1, s * 0.3, 0, "far", quiet({ name = "Tower" }))
				q:pyramid(s * 0.26, s * 0.22, s * 0.26, -s * 1.1, s * 1.2, 0, "far", quiet({ name = "Tower" }))
			end
		end)
	end,
}

Far["far-woods"] = {
	say = "Rows of firs that close a place: the first dark, each one behind it paler.", size = { 700, 90, 700 }, folder = "Ground", air = true, options = options({ high = "height of the trees (64)", rows = "how many rows (3)", look = "look of the first row (leaf-)" }),
	make = function(pen: any, o: any, w: any)
		stay(pen)
		local random = pen.random
		local r, high = o.r or 210, o.high or 64
		local rows = o.rows or 3
		for row = 1, rows do
			local far = r + (row - 1) * 34
			local n = math.floor((o.n or math.floor(r / 5.4)) * (1 + (row - 1) * 0.12))
			local look = if row == 1 then o.look or "leaf-" elseif row == 2 then "leaf" else "far"
			around(pen, o, far, n, row * 0.4, function(p: any)
				local h = high * random:number(0.72, 1.25)
				local q = p:at(random:number(-8, 8), 0, random:number(-11, 11))
				local x, _, z = q:point(0, 0, 0)
				local ground: number? = if w ~= nil then w:height(x, z) else 0
				if not ground then
					return
				end
				local y = ground - (select(2, pen:point(0, 0, 0))) - 2
				q:form("trunk", 3.4, h * 0.4, 3.4, 0, y + h * 0.2, 0, if row == 3 then look else "trunk-", QUIET)
				for i, one in { { 0.56, 0.5, 0.4 }, { 0.42, 0.42, 0.66 }, { 0.26, 0.34, 0.85 } } do
					q:form("skirt", h * one[1], h * one[2], h * one[1], 0, y + h * one[3], 0, look .. (if i == 1 then "~-" else "~"), quiet({ ry = random:number(0, 360), name = "Far tree" }))
				end
			end)
		end
	end,
}

Far.forest = {
	say = "A wood that closes a place: leaf trees at its edge, firs behind them in groups of one height, a clearing here and there. One mesh a tree.", size = { 500, 45, 500 }, folder = "Ground", air = true,
	options = options({ deep = "how far the wood goes back (120)", gap_near = "studs between two trees at the edge (12)", free = "true or false: keep pieces, ways and wanted views open (true)", leaf = "share of leaf trees at the edge (0.55)" }),
	make = function(pen: any, o: any, w: any)
		stay(pen)
		local random = pen.random
		local r, deep = o.r or 128, o.deep or 120
		local cx, _, cz = pen:point(0, 0, 0)
		local foot = select(2, pen:point(0, 0, 0))
		local grid: { [number]: { { number } } } = {}
		local function crowded(x: number, z: number, room: number): boolean
			local gx, gz = math.floor(x / 24), math.floor(z / 24)
			for i = gx - 1, gx + 1 do
				for k = gz - 1, gz + 1 do
					for _, p in grid[i * 4096 + k] or {} do
						if (p[1] - x) ^ 2 + (p[2] - z) ^ 2 < room * room then
							return true
						end
					end
				end
			end
			return false
		end
		local tries = math.floor((r + deep) ^ 2 * 0.16)
		for _ = 1, tries do
			local a = random:number(0, 2 * math.pi)
			local far = math.sqrt(random:number((r - 10) ^ 2, (r + deep) ^ 2))
			local x, z = math.sin(a) * far, math.cos(a) * far
			local turn = math.deg(a)
			local back = (far - r) / deep -- 0 at the edge, 1 at the end
			if o.gap and math.abs((turn - o.gap[1] + 540) % 360 - 180) < o.gap[2] / 2 then
				continue
			end
			-- the edge is no circle, and there are clearings
			if far < r + 14 * Shape.noise(cx + x, cz + z, 40, 9) or (back > 0.15 and Shape.noise(cx + x, cz + z, 34, 14) > 0.3) then
				continue
			end
			if crowded(x, z, (o.gap_near or 12) + math.max(0, back) * 6) then
				continue
			end
			if o.free ~= false and w ~= nil and back < 0.7 and not w:free(cx + x, cz + z, 5, true) then
				continue
			end
			if w ~= nil and w.ways ~= nil and back < 0.7 then
				local onWay = false
				for _, way in w.ways do
					onWay = onWay or (way.way:distance(cx + x, cz + z)) < way.width / 2 + 5
				end
				if onWay then
					continue
				end
			end
			local ground: number? = if w ~= nil then w:height(cx + x, cz + z) else 0
			if not ground then
				continue
			end
			local at = math.floor(x / 24) * 4096 + math.floor(z / 24)
			grid[at] = grid[at] or {}
			table.insert(grid[at], { x, z })
			-- neighbours have about the same height and tone, so that the wood falls into groups
			local patch = Shape.noise(cx + x, cz + z, 46, 23)
			local size = (1.12 + patch * 0.9 + math.max(0, back) * 0.2) * random:number(0.86, 1.14)
			local p = pen:at(x, ground - foot, z, random:number(0, 360), random:number(-2, 2), random:number(-2, 2))
			local tone = if patch > 0.12 then "+" elseif patch < -0.12 then "-" else ""
			if random:number() < (o.leaf or 0.55) - back * 2.2 + Shape.noise(cx + x, cz + z, 30, 5) * 1.4 then
				local h = 22 * size
				p:form("leaf-tree", h * random:number(0.66, 0.82), h, h * random:number(0.6, 0.74), 0, h / 2 - 1, 0, (if random:chance(0.3) then "leaf2~" else "leaf~") .. tone, quiet({ name = "Tree", CastShadow = back < 0.25 }))
				if back < 0.12 then -- the first ones show a trunk
					p:tube({ 0, -1, 0 }, { 0, h * 0.4, 0 }, 2.6, "trunk", quiet({ name = "Trunk" }))
				end
			else
				local h = 33 * size
				local wide = h * random:number(0.4, 0.5)
				local near = back < 0.3
				p:form(if near then "fir" else "far-fir", wide, h, wide * 0.96, 0, h * 0.46 - 1, 0, "fir~" .. tone, quiet({ name = "Tree", CastShadow = back < 0.4 }))
			end
		end
	end,
}

Far["far-skyline"] = {
	say = "The towers of a big city behind the street, with a few lit windows and red lamps.", size = { 1200, 260, 1200 }, folder = "Ground", air = true, options = options({ high = "height of the towers (150)", lit = "0 to 1: how many towers have lit windows (0.35)" }),
	make = function(pen: any, o: any)
		stay(pen)
		local random = pen.random
		local r, high = o.r or 330, o.high or 150
		for row = 1, 2 do
			around(pen, o, r * (1 + (row - 1) * 0.42), if row == 1 then o.n or 26 else 22, row * 0.35, function(p: any, i: any)
				local w, d, h = random:number(30, 52), random:number(24, 40), high * random:number(0.45, 1.25) * (1 + (row - 1) * 0.35)
				local q = p:at(0, -4, random:number(-26, 26), random:number(-10, 10))
				q:box(w, h, d, 0, 0, 0, if row == 1 then "far~" else "far~+", quiet({ name = "Tower" }))
				if random:chance(0.5) then
					q:box(w * 0.6, h * 0.16, d * 0.6, 0, h, 0, "far~", quiet({ name = "Tower" }))
				end
				-- strips of windows
				if random:chance(o.lit or 0.35) then
					for k = 1, random:whole(1, 3) do
						q:box(3, 4.4, 0.6 + k * 0.4, (k - 2 + random:number(-0.3, 0.3)) * w * 0.28, h * random:number(0.3, 0.9), d / 2 + 0.3, "window~", quiet({ name = "Lit windows", Transparency = 0.3 }))
					end
				end
				if i % 9 == 0 then
					q:box(1, 24, 1, 0, h, 0, "far", quiet({ name = "Mast" }))
					q:ball(3, 0, h + 25, 0, "danger", quiet({ name = "Lamp" }))
				end
			end)
		end
	end,
}

Far.planet = {
	say = "A large planet with a ring and a small moon in the black outside.", size = { 700, 700, 700 }, folder = "Ground", air = true, options = { r = "distance (820)", angle = "direction in degrees, 0 = +z (200)", up = "height of its middle (90)", s = "diameter (430)", look = "colour (accent2)" },
	make = function(pen: any, o: any)
		stay(pen)
		local a, r, s = math.rad(o.angle or 200), o.r or 820, o.s or 430
		local p = pen:at(math.sin(a) * r, o.up or 90, math.cos(a) * r, math.deg(a) + 180, 0, 18)
		local look = o.look or "accent2"
		p:ball(s, 0, 0, 0, look .. "--", quiet({ name = "Planet", Material = pen:look("far").Material }))
		for i = -2, 2 do -- bands of cloud lie a little over the ground
			local y = i * s * 0.15 - s * (0.03 + 0.012 * (i % 2)) / 2
			local d = 2 * math.sqrt((s / 2) ^ 2 - (i * s * 0.15) ^ 2)
			p:pole(s * (0.03 + 0.012 * (i % 2)), d * 1.004, 0, y, 0, if i % 2 == 0 then look .. "-" else look, quiet({}))
		end
		p:pole(0.8, s * 1.9, 0, -0.4, 0, "far+", quiet({ name = "Ring", Transparency = 0.55 }))
		p:pole(1.6, s * 1.62, 0, -0.8, 0, "accent+", quiet({ name = "Ring", Transparency = 0.5 }))
		local m = pen:at(math.sin(a - 0.5) * r * 0.8, (o.up or 90) + s * 0.42, math.cos(a - 0.5) * r * 0.8)
		m:ball(s * 0.12, 0, 0, 0, "stone", quiet({ name = "Moon" }))
	end,
}

Far["sky-lanterns"] = {
	say = "Paper lanterns that float up into the night.", size = { 200, 120, 200 }, folder = "Lights", air = true, options = { n = "how many (24)", r = "radius of the cloud (90)", low = "lowest height (26)", high = "highest (110)" },
	make = function(pen: any, o: any)
		local random = pen.random
		for i = 1, o.n or 24 do
			local a, d = random:number(0, 6.28), math.sqrt(random:number()) * (o.r or 90)
			local y = random:number(o.low or 26, o.high or 110)
			local p = pen:at(math.cos(a) * d, y, math.sin(a) * d, random:number(0, 90), random:number(-7, 7), random:number(-7, 7)):sized(random:number(0.8, 1.5))
			p:box(1.7, 2.3, 1.7, 0, 0, 0, if i % 4 == 0 then "glow+" else "glow", quiet({ Transparency = 0.12, name = "Sky lantern" }))
			p:box(1.9, 0.2, 1.9, 0, 2.3, 0, "cloth", quiet({ name = "Sky lantern" }))
		end
	end,
}

Far.birds = {
	say = "A loose flock of birds high up.", size = { 60, 20, 60 }, folder = "Props", air = true, options = { n = "how many (7)", high = "height (70)" },
	make = function(pen: any, o: any)
		local random = pen.random
		for i = 1, o.n or 7 do
			local p = pen:at(-18 + i * 5 + random:number(-2, 2), (o.high or 70) + random:number(-5, 5), math.abs(i - 4) * 5 + random:number(-2, 2), random:number(-14, 14))
			local up = random:number(8, 30)
			for _, s in { -1, 1 } do
				p:bar(2.6, 0.16, 0.9, s * 1.2, math.sin(math.rad(up)) * 1.2, 0, "white", quiet({ rz = s * up, name = "Wing" }))
			end
			p:bar(0.5, 0.4, 1.8, 0, 0, 0.1, "white", quiet({ name = "Bird" }))
		end
	end,
}

return Far

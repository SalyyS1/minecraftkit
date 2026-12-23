--!strict
-- @part world/land | the ground of terrain worlds: one height function made of simple shapes, and its materials | needs world/shape, world/terrain
--
-- A land is a list of shapes, laid over each other from first to last. Each shape is a small table:
--
--   shapes = {
--       { "hills", high = 5, wide = 70 },                      -- soft waves
--       { "hill", x = -44, z = -30, r = 36, high = 26, steep = 0.5 },
--       { "plateau", x = 60, z = -60, r = 40, level = 22 },     -- flat top, steep sides
--       { "valley", points = { {0,-200}, {0,200} }, wide = 60, level = 6 },
--       { "river", points = { {-200,20}, {0,40}, {200,-10} }, wide = 18, deep = 7 },
--       { "pond", x = 20, z = 40, r = 16, deep = 5 },
--       { "island", r = 150, shore = 36, deep = 16 },           -- everything outside falls into the sea
--       { "ring", r = 190, high = 60 },                         -- hills around it: nobody sees the end of the world
--       { "cave", from = { 0, 10, 0 }, to = { 40, 12, -30 }, r = 9 },
--   }
--
-- or `height = function(x: any, z: any) return 8 end`, or both (the function first).
-- Places for houses (pads) and ways are laid over it by World, so floors and paths fit without a gap.

local Shape = require("./shape")
local Terrain = require("./terrain")

local Land = {}
Land.__index = Land

export type Land = any

local smooth, noise, rough = Shape.smooth, Shape.noise, Shape.rough
local sqrt, abs, min, max, clamp = math.sqrt, math.abs, math.min, math.max, math.clamp

local function pair(p: any): (number, number)
	return p.x or 0, p.z or 0
end

-- Every shape: given its table and the seed, a function (x, z, h) -> h
local MAKE: { [string]: (s: any, seed: number, land: Land) -> (number, number, number) -> number } = {}

function MAKE.hills(s: any, seed: any)
	local high, wide = s.high or 5, s.wide or 70
	return function(x: any, z: any, h: any)
		return h + high * 1.6 * rough(x, z, wide, seed)
	end
end

function MAKE.hill(s: any, seed: any)
	local cx, cz = pair(s)
	local r, rz, high = s.r or 40, s.rz or s.r or 40, s.high or 20
	local steep = clamp(s.steep or 0.3, 0, 0.92) -- 0 = a soft hump, 0.9 = nearly a cliff
	local wild = s.wild or 0.22
	return function(x: any, z: any, h: any)
		local dx, dz = (x - cx) / r, (z - cz) / rz
		local d2 = dx * dx + dz * dz
		if d2 > 2.4 then
			return h
		end
		local d = sqrt(d2) + wild * noise(x, z, r * 0.55, seed) + wild * 0.5 * noise(x, z, r * 0.23, seed + 2)
		return h + high * smooth(1, steep, d)
	end
end

function MAKE.mountain(s: any, seed: any)
	local cx, cz = pair(s)
	local r, high = s.r or 80, s.high or 90
	return function(x: any, z: any, h: any)
		local d = sqrt((x - cx) ^ 2 + (z - cz) ^ 2) / r
		if d > 1.25 then
			return h
		end
		d += 0.16 * noise(x, z, r * 0.5, seed)
		local body = max(0, 1 - d)
		local ridge = 1 - 2.1 * abs(noise(x, z, r * 0.42, seed + 4)) -- sharp crests
		return h + high * (body ^ 1.35) * (0.62 + 0.55 * ridge)
	end
end

function MAKE.plateau(s: any, seed: any)
	local cx, cz = pair(s)
	local r, rz, level, edge = s.r or 40, s.rz or s.r or 40, s.level or 20, s.edge or 7
	local wild = s.wild or 0.18
	return function(x: any, z: any, h: any)
		local d = sqrt(((x - cx) / r) ^ 2 + ((z - cz) / rz) ^ 2)
		if d > 1.6 then
			return h
		end
		d += wild * noise(x, z, r * 0.6, seed) + wild * 0.4 * noise(x, z, r * 0.2, seed + 1)
		local t = smooth(1 + edge / r, 1 - edge / r, d)
		return h + (level - h) * t
	end
end

function MAKE.island(s: any, seed: any)
	local cx, cz = pair(s)
	local r, rz = s.r or 150, s.rz or s.r or 150
	local shore, deep, wild = s.shore or 36, s.deep or 16, s.wild or 0.15
	return function(x: any, z: any, h: any)
		local dx, dz = (x - cx) / r, (z - cz) / rz
		local d = sqrt(dx * dx + dz * dz)
		if d < 0.45 then
			return h
		end
		-- bays and capes come from the angle, small notches from the place
		local turn = math.atan2(dz, dx)
		d += wild * noise(math.cos(turn) * 100, math.sin(turn) * 100, 70, seed) + wild * 0.35 * noise(x, z, 34, seed + 5)
		-- the beach is wide on one side and short on another
		local beach = shore * (0.75 + 0.9 * (0.5 + noise(math.cos(turn) * 100, math.sin(turn) * 100, 95, seed + 9)))
		local inner = 1 - beach / r
		local dry = h + (-0.6 - h) * smooth(inner, 1, d)
		return dry - (deep - 0.6) * smooth(0.985, 1 + (s.slope or 60) / r, d)
	end
end

function MAKE.ring(s: any, seed: any)
	local cx, cz = pair(s)
	local r, high, wide = s.r or 200, s.high or 50, s.wide or 60
	local gaps = s.gaps or (if s.gap then { s.gap } else {}) -- { angle, how wide } in degrees: a way out to look through
	return function(x: any, z: any, h: any)
		local dx, dz = x - cx, z - cz
		local d = sqrt(dx * dx + dz * dz)
		if d < r - wide * 0.7 then
			return h
		end
		local t = smooth(r - wide * 0.45, r + wide * 0.55, d + 22 * noise(x, z, 60, seed))
		local up = high * (0.72 + 0.9 * rough(x, z, 85, seed + 3))
		for _, gap in gaps do
			local a = math.deg(math.atan2(dx, dz))
			local off = abs((a - gap[1] + 540) % 360 - 180)
			up *= smooth(gap[2] * 0.35, gap[2] * 0.75, off)
		end
		return h + max(0, up) * t
	end
end

function MAKE.valley(s: any, seed: any)
	local way = Shape.way(Shape.curve(s.points, 16))
	local wide, level = s.wide or 60, s.level
	return function(x: any, z: any, h: any)
		local d = way:distance(x, z)
		if d > wide * 1.3 then
			return h
		end
		d += wide * 0.25 * noise(x, z, wide * 0.8, seed)
		local to = if level then level else h - (s.deep or 12)
		return h + (min(to, h) - h) * smooth(wide * 0.95, wide * 0.3, d)
	end
end

function MAKE.river(s: any, seed: any, land: any)
	local way = Shape.way(Shape.curve(s.points, 10))
	local wide, deep = s.wide or 18, s.deep or 7
	local bank = s.bank or 14
	local level = s.level or land.water or 0
	return function(x: any, z: any, h: any)
		local d = way:distance(x, z)
		local half = wide / 2 * (1 + 0.5 * noise(x, z, 40, seed))
		if d > half + bank * 1.5 then
			return h
		end
		local to = level + 1.1 -- the banks come down to just above the water
		local shoreless = h + (to - h) * smooth(half + bank, half + 1, d)
		return shoreless + (level - deep - shoreless) * smooth(half + 1.5, half * 0.35, d)
	end
end

function MAKE.pond(s: any, seed: any, land: any)
	local cx, cz = pair(s)
	local r, rz, deep = s.r or 16, s.rz or s.r or 16, s.deep or 5
	local level = s.level or land.water or 0
	return function(x: any, z: any, h: any)
		local d = sqrt(((x - cx) / r) ^ 2 + ((z - cz) / rz) ^ 2)
		if d > 2.4 then
			return h
		end
		d += 0.3 * noise(x, z, r * 0.9, seed)
		local banks = h + (level + 1.0 - h) * smooth(1.9, 1.08, d)
		return banks + (level - deep - banks) * smooth(1.08, 0.4, d)
	end
end

function MAKE.terrace(s: any, seed: any)
	local step, soft = s.step or 6, s.soft or 0.25
	return function(x: any, z: any, h: any)
		local v = h / step + 0.25 * noise(x, z, 40, seed)
		local base = math.floor(v)
		return (base + smooth(0.5 - soft, 0.5 + soft, v - base)) * step
	end
end

-- ----------------------------------------------------------------------------------------------- the land

function Land.new(spec: any, ground: any, seed: number): Land
	local size = spec.size or { 512, 512 }
	local land = setmetatable({
		size = size, water = spec.water, base = spec.base or 8, seed = seed, ground = ground,
		floor = spec.floor or -28, roof = spec.roof or 120, sea = spec.sea or 0,
		first = spec.height, layers = {}, pads = {}, ways = {}, paints = {}, caves = {}, cache = nil,
		beach = spec.beach, snow = spec.snow,
	}, Land) :: any
	for i, shape in spec.shapes or {} do
		if shape[1] == "cave" then
			table.insert(land.caves, shape)
		else
			local make = MAKE[shape[1]]
			if not make then
				local names = { "cave" }
				for name in MAKE do
					table.insert(names, name)
				end
				table.sort(names)
				error(`There is no ground shape "{tostring(shape[1])}". There are: {table.concat(names, ", ")}`, 0)
			end
			table.insert(land.layers, make(shape, (seed % 97) * 1.37 + i * 5.31, land))
		end
	end
	return land
end

-- The ground before pads and ways.
function Land.raw(self: Land, x: number, z: number): number
	local first: any = self.first
	local h: number = if first ~= nil then first(x, z) else self.base
	for _, layer in self.layers do
		h = layer(x, z, h)
	end
	return h
end

local function padded(self: Land, x: number, z: number, h: number): number
	for _, pad in self.pads do
		local dx, dz = x - pad.x, z - pad.z
		if dx * dx + dz * dz < pad.far then
			local d = Shape.toRect(x, z, pad.x, pad.z, pad.hw, pad.hd, pad.turn)
			if d < pad.soft then
				h += (pad.level - h) * smooth(pad.soft, 0, d)
			end
		end
	end
	return h
end

function Land.height(self: Land, x: number, z: number): number
	local h = padded(self, x, z, self:raw(x, z))
	for _, way in self.ways do
		if x > way.x0 and x < way.x1 and z > way.z0 and z < way.z1 then
			local d, along = way.way:distance(x, z)
			local t = smooth(way.half + way.soft, way.half * 0.8, d)
			if t > 0 then
				local at = along / way.every
				local i = math.floor(at)
				local a = way.levels[i + 1]
				local b = way.levels[i + 2] or a
				h += (a + (b - a) * (at - i) - h) * t
			end
		end
	end
	return h
end

function Land.slope(self: Land, x: number, z: number): number
	local dx = self:height(x + 2, z) - self:height(x - 2, z)
	local dz = self:height(x, z + 2) - self:height(x, z - 2)
	return sqrt(dx * dx + dz * dz) / 4
end

-- Where the ground itself lies: a hand lower beside paving, so that its kerb stands out.
function Land.lie(self: Land, x: number, z: number): number
	return self:height(x, z) - (if self.sunk then self.sunk(x, z) else 0)
end

-- A flat place for a house: level inside, soft `soft` studs around it.
function Land.pad(self: Land, x: number, z: number, hw: number, hd: number, turn: number?, level: number?, soft: number?): number
	local y = level or self:height(x, z)
	local edge = soft or 12
	table.insert(self.pads, { x = x, z = z, hw = hw, hd = hd, turn = turn or 0, level = y, soft = edge, far = (sqrt(hw * hw + hd * hd) + edge) ^ 2 })
	return y
end

-- Presses a way into the ground: no steps, never steeper than `steep`, a hand deeper than the grass beside it.
function Land.way(self: Land, points: { { number } }, width: number, how: any)
	local way = Shape.way(points)
	local every = 4
	local n = max(1, math.ceil(way.long / every))
	local level = {}
	for i = 0, n do
		local x, z = way:at(i * every)
		level[i + 1] = self:height(x, z)
	end
	local window = max(1, math.floor((how.even or 14) / every))
	for _ = 1, 2 do
		local new = {}
		for i = 1, n + 1 do
			local sum, count = 0, 0
			for k = max(1, i - window), min(n + 1, i + window) do
				sum += level[k]
				count += 1
			end
			new[i] = sum / count
		end
		-- both ends stay where they are, so that ways meet houses, docks and each other
		for i = 1, n + 1 do
			local keep = max(smooth(window, 0, i - 1), smooth(window, 0, n + 1 - i))
			new[i] += (level[i] - new[i]) * keep
		end
		level = new
	end
	for i = 1, n + 1 do
		level[i] -= how.sink or 0.25
	end
	local half, soft = width / 2, how.soft or 7
	local x0, x1, z0, z1 = math.huge, -math.huge, math.huge, -math.huge
	for _, p in points do
		x0, x1, z0, z1 = min(x0, p[1]), max(x1, p[1]), min(z0, p[2]), max(z1, p[2])
	end
	local pad = half + soft
	table.insert(self.ways, {
		way = way, levels = level, every = every, half = half, soft = soft, material = how.material,
		x0 = x0 - pad, x1 = x1 + pad, z0 = z0 - pad, z1 = z1 + pad, ragged = how.ragged or 1.2,
	})
end

-- Another material on purpose: { material = "Mud", x, z, r } or { material = "Ground", points, wide } or { ..., w, d, turn }
function Land.paint(self: Land, paint: any)
	local own = table.clone(paint)
	if own.points then
		own.way = Shape.way(own.points)
	end
	table.insert(self.paints, own)
end

local function painted(self: Land, x: number, z: number): string?
	for i = #self.paints, 1, -1 do
		local p = self.paints[i]
		local edge = (p.ragged or 2) * 2 * noise(x, z, 9, 40 + i)
		local inside
		if p.way then
			inside = p.way:distance(x, z) < (p.wide or 8) / 2 + edge
		elseif p.w then
			inside = Shape.toRect(x, z, p.x or 0, p.z or 0, p.w / 2, (p.d or p.w) / 2, p.turn) < edge
		else
			inside = sqrt((x - (p.x or 0)) ^ 2 + (z - (p.z or 0)) ^ 2) < (p.r or 10) + edge
		end
		if inside then
			return p.material
		end
	end
	return nil
end

-- The material on top at a place, from height, slope, paths and water.
function Land.surface(self: Land, x: number, z: number, h: number, slope: number): (string, string)
	local g = self.ground
	local under = g.under or "Ground"
	local wobble = noise(x, z, 13, 21)
	local steep = g.steepAt or 0.85
	if slope > steep + wobble * 0.3 then
		local rocks = g.steep or { "Rock" }
		return rocks[if #rocks > 1 and noise(x, h, 11, 33) > 0.12 then 2 else 1], rocks[1]
	end
	local own = painted(self, x, z)
	if own then
		return own, under
	end
	for _, way in self.ways do
		if way.material and x > way.x0 and x < way.x1 and z > way.z0 and z < way.z1 then
			local d = way.way:distance(x, z)
			if d < way.half - 0.6 + way.ragged * 2 * noise(x, z, 8, 12) then
				return way.material, under
			end
		end
	end
	if self.water then
		local over = h - self.water
		local beach = self.beach or g.beach or 2.6
		if over < beach + 2.4 * wobble then
			return if over < -5 then g.bed or g.shore or "Sand" else g.shore or "Sand", g.shore or "Sand"
		end
	end
	if self.snow and h > self.snow + 8 * wobble then
		return "Snow", under
	end
	if g.patch and noise(x, z, g.patchWide or 26, 51) + 0.35 * noise(x, z, 9, 52) > (g.patchAt or 0.14) then
		return g.patch, under
	end
	return g.top or "Grass", under
end

local function caver(self: Land): ((number, number, number) -> number)?
	if #self.caves == 0 then
		return nil
	end
	local list = {}
	for i, c in self.caves do
		local a, b, r = c.from, c.to, c.r or 9
		table.insert(list, {
			a = a, dx = b[1] - a[1], dy = b[2] - a[2], dz = b[3] - a[3], r = r, seed = i * 3.1,
			x0 = min(a[1], b[1]) - r - 5, x1 = max(a[1], b[1]) + r + 5, y0 = min(a[2], b[2]) - r - 5, y1 = max(a[2], b[2]) + r + 5,
			z0 = min(a[3], b[3]) - r - 5, z1 = max(a[3], b[3]) + r + 5, flat = c.flat ~= false,
		})
	end
	return function(x: any, y: any, z: any)
		local empty = 0
		for _, c in list do
			if x > c.x0 and x < c.x1 and y > c.y0 and y < c.y1 and z > c.z0 and z < c.z1 then
				local px, py, pz = x - c.a[1], y - c.a[2], z - c.a[3]
				local l2 = c.dx * c.dx + c.dy * c.dy + c.dz * c.dz
				local t = if l2 > 0 then clamp((px * c.dx + py * c.dy + pz * c.dz) / l2, 0, 1) else 0
				local ex, ey, ez = px - c.dx * t, py - c.dy * t, pz - c.dz * t
				if c.flat and ey < 0 then
					ey *= 2.2 -- a floor to walk on instead of a tube
				end
				local r = c.r * (1 + 0.5 * math.noise(x / 14 + c.seed, y / 14, z / 14))
				local solid = clamp((sqrt(ex * ex + ey * ey + ez * ez) - r) / 4, 0, 1)
				empty = max(empty, 1 - solid)
			end
		end
		return empty
	end
end

-- Bytes for Terrain.SmoothGrid and the count of cells per material.
function Land.encode(self: Land): (string, { [string]: number })
	local hw, hd = math.ceil(self.size[1] / 8) * 4, math.ceil(self.size[2] / 8) * 4
	local far = math.ceil(max(self.sea, 0) / 256) * 128 -- the sea may go on where the land has ended
	local wx, wz = max(hw, far), max(hd, far)
	-- heights once per cell and one row more on each side, for the slopes
	local wide = hw / 2 + 2
	local grid, lowest: number, highest: number = {}, math.huge, -math.huge
	for iz = 0, hd / 2 + 1 do
		for ix = 0, hw / 2 + 1 do
			local h = self:lie(-hw + (ix - 0.5) * 4, -hd + (iz - 0.5) * 4)
			grid[iz * wide + ix] = h
			lowest, highest = min(lowest, h), max(highest, h)
		end
	end
	local bottom = max(self.floor, math.floor((min(lowest, self.water or lowest) - 10) / 4) * 4)
	local top = math.ceil((max(highest, self.water or highest) + 6) / 4) * 4
	local g = self.ground
	local blob, used = Terrain.encode({
		lo = { -wx, bottom, -wz }, hi = { wx, top, wz }, water = self.water, crust = 5, carve = caver(self), land = { -hw, -hd, hw, hd },
		column = function(x: any, z: any)
			if x < -hw or x > hw or z < -hd or z > hd then
				return -1e6, g.shore or "Sand", nil
			end
			local ix, iz = math.floor((x + hw) / 4) + 1, math.floor((z + hd) / 4) + 1
			local i = iz * wide + ix
			local h = grid[i]
			local dx, dz = grid[i + 1] - grid[i - 1], grid[i + wide] - grid[i - wide]
			local slope = sqrt(dx * dx + dz * dz) / 8
			return h, self:surface(x, z, h, slope)
		end,
	})
	self.lowest, self.highest = lowest, highest
	return blob, used
end

return Land

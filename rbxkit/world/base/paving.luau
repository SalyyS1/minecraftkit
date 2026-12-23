--!strict
-- @part world/paving | squares and ways of uneven flat stones in dark earth, with one kerb around all of them | needs world/pen, world/shape, world/mesh
--
--   w:path({ { 0, 90 }, { -6, 40 }, { 0, 20 } }, { width = 12, kind = "paving" })       -- a way
--   w:pave({ x = 0, z = -4, w = 64, d = 53, round = 9 })                                -- a square with round corners
--   w:pave({ x = 0, z = -4, r = 26 })                                                   -- a round place
--
-- All ways and squares of a world melt into one floor: the joints run on where they meet, and the kerb goes around the whole.
-- It is laid when the world is saved (Paving.lay): a net of cells is drawn over the floor, and every cell gets the chipped stone whose
-- outline fills it best, turned and stretched to it. No stone looks like its neighbour, no picture and no upload is needed.

local Mesh = require("../mesh") :: any
local Pen = require("./pen") :: any
local Shape = require("./shape")
local roblox: any = require("@lune/roblox")
local Instance, CFrame = roblox.Instance :: any, roblox.CFrame :: any

local Paving = {}

type Poly = { { number } }

local sin, cos, abs, sqrt, max, min, floor, huge, pi = math.sin, math.cos, math.abs, math.sqrt, math.max, math.min, math.floor, math.huge, math.pi
local DEEP = 0.5 -- the lawn beside the stones lies this much lower

-- One more piece of floor: { points, wide } or { x, z, w, d, turn, round } or { x, z, r }
function Paving.add(w: any, area: any)
	local own = table.clone(area)
	if own.points then
		own.way = Shape.way(own.points)
		own.half = (own.wide or 12) / 2
		own.x0, own.x1, own.z0, own.z1 = huge, -huge, huge, -huge
		for _, p in own.points do
			own.x0, own.x1, own.z0, own.z1 = min(own.x0, p[1] - own.half), max(own.x1, p[1] + own.half), min(own.z0, p[2] - own.half), max(own.z1, p[2] + own.half)
		end
	else
		own.x, own.z = own.x or 0, own.z or 0
		local far = own.r or sqrt((own.w / 2) ^ 2 + ((own.d or own.w) / 2) ^ 2)
		own.x0, own.x1, own.z0, own.z1 = own.x - far, own.x + far, own.z - far, own.z + far
	end
	w.floors = w.floors or {}
	table.insert(w.floors, own)
end

-- Studs to the edge of the whole floor, negative on it. More than 24 studs away it only says "far".
function Paving.edge(w: any, x: number, z: number): number
	local best = huge
	for _, a in w.floors or {} do
		if x < a.x0 - 24 or x > a.x1 + 24 or z < a.z0 - 24 or z > a.z1 + 24 then
			continue
		end
		local d
		if a.way then
			d = (a.way:distance(x, z)) - a.half + 0.25 * sin(x * 0.4 + z * 0.23)
		elseif a.r then
			d = sqrt((x - a.x) ^ 2 + (z - a.z) ^ 2) - a.r
		else
			local round = a.round or 6
			d = Shape.toRect(x, z, a.x, a.z, a.w / 2 - round, (a.d or a.w) / 2 - round, a.turn)
			d = max(d, -round) - round + 0.4 * sin(x * 0.33) * cos(z * 0.29)
		end
		if best == huge then
			best = d
		else -- a soft corner where two meet
			local h = max(0, 1 - abs(best - d) / 5)
			best = min(best, d) - h * h * 1.25
		end
	end
	return best
end

-- How far the ground around the floor is pressed down.
function Paving.drop(w: any, x: number, z: number): number
	local d = Paving.edge(w, x, z)
	return if d > 14 then 0 else DEEP * Shape.smooth(14, 1.5, d)
end

-- ----------------------------------------------------------------------------------------------- the net

-- The part of a convex shape where (p - a) . n <= 0
local function cut(p: Poly, ax: number, az: number, nx: number, nz: number): Poly
	local out: Poly = {}
	local n = #p
	for i = 1, n do
		local a, b = p[i], p[i % n + 1]
		local s, t = (a[1] - ax) * nx + (a[2] - az) * nz, (b[1] - ax) * nx + (b[2] - az) * nz
		if s <= 0 then
			table.insert(out, a)
		end
		if (s < 0 and t > 0) or (s > 0 and t < 0) then
			local k = s / (s - t)
			table.insert(out, { a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k })
		end
	end
	return out
end

local function area(p: Poly): number
	local sum = 0
	for i, a in p do
		local b = p[i % #p + 1]
		sum += a[1] * b[2] - b[1] * a[2]
	end
	return abs(sum) / 2
end

-- Studs from the middle to the edge of a shape in 16 directions; the shape is stretched to a square of 1 x 1 first.
local WAYS = 16
local function reach(p: Poly, cx: number, cz: number, w: number, d: number): { number }
	local out = table.create(WAYS, 0.5)
	local n = #p
	for k = 0, WAYS - 1 do
		local a = k * 2 * pi / WAYS
		local dx, dz = cos(a), sin(a)
		for i = 1, n do
			local q, r = p[i], p[i % n + 1]
			local x0, z0, x1, z1 = (q[1] - cx) / w, (q[2] - cz) / d, (r[1] - cx) / w, (r[2] - cz) / d
			local ex, ez = x1 - x0, z1 - z0
			local det = dx * ez - dz * ex
			if abs(det) > 1e-9 then
				local t, u = (x0 * ez - z0 * ex) / det, (x0 * dz - z0 * dx) / det
				if t > 0 and u >= -1e-6 and u <= 1.000001 then
					out[k + 1] = t
					break
				end
			end
		end
	end
	return out
end

local shapes: { { number } }? = nil
local function outlines(): { { number } }
	if not shapes then
		local list = {}
		for i, flat in Mesh.outlines("flag") do
			local p: Poly = {}
			for k = 1, #flat, 2 do
				p[(k + 1) / 2] = { flat[k], flat[k + 1] }
			end
			list[i] = reach(p, 0, 0, 1, 1)
		end
		shapes = list
	end
	return shapes :: any
end

local function key(x: number, z: number): number
	return floor(x) * 4096 + floor(z)
end

-- Every stone: { shape, x, z, turn, wide, deep }
function Paving.stones(w: any, random: any, size: number): { { number } }
	local x0, x1, z0, z1 = huge, -huge, huge, -huge
	for _, a in w.floors do
		x0, x1, z0, z1 = min(x0, a.x0), max(x1, a.x1), min(z0, a.z0), max(z1, a.z1)
	end
	-- seeds on a wild grid; some are left out, so that a few stones become large
	local seeds: Poly = {}
	local row = 0
	for z = z0, z1, size * 0.87 do
		row += 1
		for x = x0 + (row % 2) * size / 2, x1, size do
			local px, pz = x + random:number(-0.36, 0.36) * size, z + random:number(-0.36, 0.36) * size
			if not random:chance(0.12) and Paving.edge(w, px, pz) < -0.9 then
				table.insert(seeds, { px, pz })
			end
		end
	end
	local spots: Poly = {}
	for z = z0, z1, size * 0.2 do
		for x = x0, x1, size * 0.2 do
			if Paving.edge(w, x, z) < -0.1 then
				table.insert(spots, { x, z })
			end
		end
	end
	local cell = size * 1.3
	local net: { [number]: { number } } = {}
	local function sort(list: Poly)
		net = {}
		for i, s in list do
			local at = key(s[1] / cell, s[2] / cell)
			net[at] = net[at] or {}
			table.insert(net[at], i)
		end
	end
	local function around(x: number, z: number, far: number, call: (number) -> ())
		local gx, gz = floor(x / cell), floor(z / cell)
		for i = gx - far, gx + far do
			for k = gz - far, gz + far do
				for _, n in net[i * 4096 + k] or {} do
					call(n)
				end
			end
		end
	end
	for _ = 1, 3 do -- each seed moves towards the middle of its cell
		sort(seeds)
		local sx, sz, n = table.create(#seeds, 0), table.create(#seeds, 0), table.create(#seeds, 0)
		for _, p in spots do
			local best, who = huge, 0
			around(p[1], p[2], 1, function(i: number)
				local d = (seeds[i][1] - p[1]) ^ 2 + (seeds[i][2] - p[2]) ^ 2
				if d < best then
					best, who = d, i
				end
			end)
			if who > 0 then
				sx[who] += p[1]
				sz[who] += p[2]
				n[who] += 1
			end
		end
		for i, s in seeds do
			if n[i] > 0 then
				seeds[i] = { s[1] * 0.35 + sx[i] / n[i] * 0.65, s[2] * 0.35 + sz[i] / n[i] * 0.65 }
			end
		end
	end
	-- the mirror image of the outer seeds stands outside, so that the outer joints run along the kerb
	local all = table.clone(seeds)
	for _, s in seeds do
		local d = Paving.edge(w, s[1], s[2])
		if d > -size * 1.5 then
			local nx, nz = Paving.edge(w, s[1] + 0.1, s[2]) - Paving.edge(w, s[1] - 0.1, s[2]), Paving.edge(w, s[1], s[2] + 0.1) - Paving.edge(w, s[1], s[2] - 0.1)
			local l = sqrt(nx * nx + nz * nz)
			if l > 1e-6 then
				table.insert(all, { s[1] - nx / l * 2 * d, s[2] - nz / l * 2 * d })
			end
		end
	end
	sort(all)
	local out = {}
	local known = outlines()
	for i, s in seeds do
		local r = size * 1.6
		local p: Poly = { { s[1] - r, s[2] - r }, { s[1] + r, s[2] - r }, { s[1] + r, s[2] + r }, { s[1] - r, s[2] + r } }
		around(s[1], s[2], 2, function(k: number)
			if k ~= i and #p > 2 then
				local q = all[k]
				local nx, nz = q[1] - s[1], q[2] - s[2]
				local l = sqrt(nx * nx + nz * nz)
				if l > 0.01 and l < r * 2.3 then
					nx, nz = nx / l, nz / l
					local half = l / 2 - 0.13 -- the joint
					p = cut(p, s[1] + nx * half, s[2] + nz * half, nx, nz)
				end
			end
		end)
		if #p < 3 or area(p) < 2.5 then
			continue
		end
		local best, one = huge, nil
		local first = random:number(0, 18)
		for turn = 0, 9 do
			local a = math.rad(first + turn * 18)
			local c, n = cos(a), sin(a)
			local t: Poly = table.create(#p)
			local ax, bx, az, bz = huge, -huge, huge, -huge
			for j, v in p do
				local x, z = v[1] * c + v[2] * n, v[2] * c - v[1] * n
				t[j] = { x, z }
				ax, bx, az, bz = min(ax, x), max(bx, x), min(az, z), max(bz, z)
			end
			local mx, mz = (ax + bx) / 2, (az + bz) / 2
			local own = reach(t, mx, mz, bx - ax, bz - az)
			for index, other in known do
				for flip = 0, WAYS / 2, WAYS / 2 do
					local miss = 0
					for k = 1, WAYS do
						local d = other[(k - 1 + flip) % WAYS + 1] - own[k]
						miss += if d > 0 then d * 1.7 else -d
					end
					if miss < best then
						best = miss
						one = { index, mx * c - mz * n, mx * n + mz * c, first + turn * 18 + (if flip > 0 then 180 else 0), bx - ax, bz - az }
					end
				end
			end
		end
		if one then
			table.insert(out, one)
		end
	end
	return out
end

-- The edge of the floor as lines of points, `out` studs outside of it.
function Paving.outline(w: any, out: number): { { { number } } }
	local step = 1.25
	local x0, x1, z0, z1 = huge, -huge, huge, -huge
	for _, a in w.floors do
		x0, x1, z0, z1 = min(x0, a.x0), max(x1, a.x1), min(z0, a.z0), max(z1, a.z1)
	end
	x0, z0 = x0 - 4, z0 - 4
	local nx, nz = math.ceil((x1 + 4 - x0) / step), math.ceil((z1 + 4 - z0) / step)
	local field = {}
	for k = 0, nz do
		for i = 0, nx do
			field[k * (nx + 1) + i] = Paving.edge(w, x0 + i * step, z0 + k * step) - out
		end
	end
	local at: { [number]: { number } }, links: { [number]: { number } } = {}, {}
	-- a crossing on the side between two corners has one number, whichever square asks for it
	local function crossing(i: number, k: number, along: boolean): number?
		local p, q = k * (nx + 1) + i, if along then k * (nx + 1) + i + 1 else (k + 1) * (nx + 1) + i
		local a, b = field[p], field[q]
		if (a < 0) == (b < 0) then
			return nil
		end
		local id = p * 2 + (if along then 0 else 1)
		if not at[id] then
			local t = if a == huge or b == huge then 0.5 else a / (a - b)
			at[id] = if along then { x0 + (i + t) * step, z0 + k * step } else { x0 + i * step, z0 + (k + t) * step }
			links[id] = {}
		end
		return id
	end
	for k = 0, nz - 1 do
		for i = 0, nx - 1 do
			local found = {}
			for _, id in { crossing(i, k, true) or -1, crossing(i + 1, k, false) or -1, crossing(i, k + 1, true) or -1, crossing(i, k, false) or -1 } do
				if id >= 0 then
					table.insert(found, id)
				end
			end
			for j = 1, #found - 1, 2 do
				table.insert(links[found[j]], found[j + 1])
				table.insert(links[found[j + 1]], found[j])
			end
		end
	end
	local order = {}
	for id in links do
		table.insert(order, id)
	end
	table.sort(order)
	local lines, seen = {}, {}
	for _, start in order do
		if not seen[start] then
			local line, id = {}, start :: number?
			while id and not seen[id] do
				seen[id] = true
				table.insert(line, at[id])
				local nextOne: number? = nil
				for _, other in links[id] do
					if not seen[other] then
						nextOne = other
						break
					end
				end
				id = nextOne
			end
			if #line > 6 then
				table.insert(line, line[1]) -- around an island of lawn or around the whole
				table.insert(lines, line)
			end
		end
	end
	return lines
end

-- Lays everything. how: size of a stone, look; level(x, z) is the height people walk on.
function Paving.lay(w: any, level: (number, number) -> number)
	if not w.floors or w.paved then
		return
	end
	w.paved = true
	local own = w.style.path or {}
	local look = own.look or "path"
	local model = Instance.new("Model")
	model.Name = "Paving"
	local pen = Pen.new(model, CFrame.new(0, 0, 0), w.style, w.row:fork("paving", #w.floors, 0))
	local quiet = { name = "Bed", CastShadow = false }
	for i, a in w.floors do -- dark earth shows in the joints
		local top = -0.32 - i * 0.013
		if a.way then
			local n = max(1, math.ceil(a.way.long / 7))
			for k = 1, n do
				local ax, az = a.way:at((k - 1) * a.way.long / n)
				local bx, bz = a.way:at(k * a.way.long / n)
				local ay, by = level(ax, az), level(bx, bz)
				local dx, dz = bx - ax, bz - az
				local long = sqrt(dx * dx + dz * dz)
				pen:at((ax + bx) / 2, (ay + by) / 2, (az + bz) / 2, math.deg(math.atan2(dx, dz)), -math.deg(math.atan2(by - ay, long))):box(a.half * 2 + 0.6, 1.4, long + 1.6, 0, top - 1.4 - (k % 2) * 0.006, 0, "joint", quiet)
			end
		elseif a.r then
			pen:pole(1.4, a.r * 2 + 0.6, a.x, level(a.x, a.z) + top - 1.4, a.z, "joint", quiet)
		else
			local round = a.round or 6
			local p = pen:at(a.x, level(a.x, a.z) + top - 1.4, a.z, a.turn or 0)
			local wide, deep = a.w, a.d or a.w
			p:box(wide + 0.4, 1.4, deep - round * 1.1, 0, 0, 0, "joint", quiet)
			p:box(wide - round * 1.1, 1.4, deep + 0.4, 0, -0.006, 0, "joint", quiet)
			p:box(wide - round * 0.55, 1.4, deep - round * 0.5, 0, -0.012, 0, "joint", quiet)
		end
	end
	local random = pen.random
	for _, s in Paving.stones(w, random:fork("net"), own.tile or 5) do
		local x, z = s[2], s[3]
		local gx, gz = level(x + 1.5, z) - level(x - 1.5, z), level(x, z + 1.5) - level(x, z - 1.5)
		local slope = sqrt(gx * gx + gz * gz) / 3
		local up = if slope > 0.004 then math.deg(math.atan2(gx, gz)) else 0
		local low = if random:chance(0.12) then random:number(-0.14, -0.08) else random:number(-0.05, 0.04) -- one in eight has sunk
		local tilt = -math.deg(math.atan(slope)) + random:number(-0.3, 0.3)
		pen:at(x, level(x, z), z, up, tilt):form("flag", s[5] * 1.09, 3.2, s[6] * 1.09, 0, low - 1.6, 0, look .. "~", { shape = s[1], ry = -s[4] - up, name = "Stone", CastShadow = false })
	end
	model.Parent = w.folders.Paths
end

return Paving

--!strict
-- @part world/facets | the ground as large plain triangles instead of terrain: a calm low poly lawn that follows hills, ways and houses | needs world/solid, world/shape
--
--   w:land({ size = { 480, 480 }, facets = true, shapes = { ... } })          -- the same shapes as for terrain (no water, no caves)
--
-- Few points where the ground is even, more where it bends, so a lawn costs some hundred wedges and nothing floats or sinks.

local roblox: any = require("@lune/roblox")
local Pen = require("./pen") :: any
local Shape = require("./shape")
local Solid = require("./solid") :: any
local Instance, CFrame = roblox.Instance :: any, roblox.CFrame :: any

local Facets = {}

local abs, max, min, sqrt, floor, huge = math.abs, math.max, math.min, math.sqrt, math.floor, math.huge
local MOST, CELL = 1100, 24

type Tri = { a: number, b: number, c: number, x: number, z: number, r: number }

-- A net of triangles that grows point by point (Delaunay).
local function net(x0: number, x1: number, z0: number, z1: number): any
	local px, pz = { x0 - 900, x1 + 900, (x0 + x1) / 2 }, { z0 - 700, z0 - 700, z1 + 1500 }
	local tris: { Tri } = {}
	local function tri(a: number, b: number, c: number): Tri
		local ax, az, bx, bz, cx, cz = px[a], pz[a], px[b], pz[b], px[c], pz[c]
		local d = 2 * (ax * (bz - cz) + bx * (cz - az) + cx * (az - bz))
		local aa, bb, cc = ax * ax + az * az, bx * bx + bz * bz, cx * cx + cz * cz
		local x = (aa * (bz - cz) + bb * (cz - az) + cc * (az - bz)) / d
		local z = (aa * (cx - bx) + bb * (ax - cx) + cc * (bx - ax)) / d
		return { a = a, b = b, c = c, x = x, z = z, r = (ax - x) ^ 2 + (az - z) ^ 2 }
	end
	tris[1] = tri(1, 2, 3)
	local self = { px = px, pz = pz }
	function self.add(x: number, z: number)
		table.insert(px, x)
		table.insert(pz, z)
		local n = #px
		local edges: { [number]: { number } }, keep: { Tri } = {}, {}
		for _, t in tris do
			if (t.x - x) ^ 2 + (t.z - z) ^ 2 < t.r then
				for _, e in { { t.a, t.b }, { t.b, t.c }, { t.c, t.a } } do
					local id = min(e[1], e[2]) * 65536 + max(e[1], e[2])
					if edges[id] then
						edges[id] = { 0, 0 } -- an inner edge: both sides go
					else
						edges[id] = e
					end
				end
			else
				table.insert(keep, t)
			end
		end
		local ids = {}
		for id, e in edges do
			if e[1] > 0 then
				table.insert(ids, id)
			end
		end
		table.sort(ids)
		for _, id in ids do
			local e = edges[id]
			local ax, az, bx, bz = px[e[1]], pz[e[1]], px[e[2]], pz[e[2]]
			if abs((bx - ax) * (z - az) - (bz - az) * (x - ax)) > 1e-6 then
				table.insert(keep, tri(e[1], e[2], n))
			end
		end
		tris = keep
	end
	function self.list(): { Tri }
		local out = {}
		for _, t in tris do
			if t.a > 3 and t.b > 3 and t.c > 3 then
				table.insert(out, t)
			end
		end
		return out
	end
	return self
end

-- Draws the ground. height(x, z) is how high it shall be. Gives a function that tells how high it came out.
function Facets.make(w: any, height: (number, number) -> number, edge: (number, number) -> number): (number, number) -> number?
	local land = w.ground
	local hw, hd = land.size[1] / 2, land.size[2] / 2
	local cx, cz = land.middle and land.middle[1] or 0, land.middle and land.middle[2] or 0
	local random = w.row:fork("facets", hw, hd)
	local x0, x1, z0, z1 = cx - hw, cx + hw, cz - hd, cz + hd
	local mesh = net(x0, x1, z0, z1)
	local grid: { [number]: { { number } } } = {}
	local count = 0
	local function near(x: number, z: number, far: number): boolean
		local r = math.ceil(far / CELL)
		local gx, gz = floor(x / CELL), floor(z / CELL)
		for i = gx - r, gx + r do
			for k = gz - r, gz + r do
				for _, p in grid[i * 4096 + k] or {} do
					if (p[1] - x) ^ 2 + (p[2] - z) ^ 2 < far * far then
						return true
					end
				end
			end
		end
		return false
	end
	local function add(x: number, z: number, room: number)
		if x < x0 or x > x1 or z < z0 or z > z1 or count >= MOST or near(x, z, room) then
			return
		end
		local at = floor(x / CELL) * 4096 + floor(z / CELL)
		grid[at] = grid[at] or {}
		table.insert(grid[at], { x, z })
		mesh.add(x + random:number(-0.01, 0.01), z + random:number(-0.01, 0.01))
		count += 1
	end
	for _, c in { { x0, z0 }, { x1, z0 }, { x0, z1 }, { x1, z1 } } do
		add(c[1], c[2], 0.1)
	end
	for t = 1, 5 do -- the outer edge is straight
		local x, z = x0 + (x1 - x0) * t / 6, z0 + (z1 - z0) * t / 6
		add(x, z0, 4)
		add(x, z1, 4)
		add(x0, z, 4)
		add(x1, z, 4)
	end
	for _, way in land.ways do
		for s = 0, way.way.long, 21 do
			local x, z, turn = way.way:at(s)
			local a = math.rad(turn)
			for _, off in { -way.half - 3, way.half + 3, 0 } do
				add(x + math.cos(a) * off, z - math.sin(a) * off, 8)
			end
		end
	end
	for _, pad in land.pads do
		local a = math.rad(pad.turn)
		for _, c in { { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, 1 } } do
			for _, more in { 1, pad.soft + 2 } do
				local x, z = c[1] * (pad.hw + more), c[2] * (pad.hd + more)
				add(pad.x + x * math.cos(a) + z * math.sin(a), pad.z - x * math.sin(a) + z * math.cos(a), 9)
			end
		end
	end
	for _ = 1, 5000 do
		local x, z = random:number(x0, x1), random:number(z0, z1)
		local r = sqrt((x - cx) ^ 2 + (z - cz) ^ 2)
		add(x, z, 38 + max(0, r - 60) * 0.4)
	end
	-- where a triangle misses the ground it gets one more point
	for _ = 1, 9 do
		local misses = {}
		for _, t in mesh.list() do
			local ax, az, bx, bz, px, pz = mesh.px[t.a], mesh.pz[t.a], mesh.px[t.b], mesh.pz[t.b], mesh.px[t.c], mesh.pz[t.c]
			local ha, hb, hc = height(ax, az), height(bx, bz), height(px, pz)
			local worst, wx, wz = 0, 0, 0
			for _, m in { { 1 / 3, 1 / 3 }, { 0.5, 0.5 }, { 0, 0.5 }, { 0.5, 0 }, { 0.6, 0.2 }, { 0.2, 0.6 }, { 0.2, 0.2 } } do
				local u, v = m[1], m[2]
				local s = 1 - u - v
				local x, z = ax * u + bx * v + px * s, az * u + bz * v + pz * s
				local miss = abs(ha * u + hb * v + hc * s - height(x, z))
				if miss > worst then
					worst, wx, wz = miss, x, z
				end
			end
			local far = max(0, sqrt((wx - cx) ^ 2 + (wz - cz) ^ 2) - 90)
			if edge(wx, wz) < 20 then -- beside a way it stays exact: walls and fences stand there
				far = 0
			end
			if worst > 0.55 + far * 0.1 then
				table.insert(misses, { worst / (0.55 + far * 0.1), wx, wz, far })
			end
		end
		if #misses == 0 then
			break
		end
		table.sort(misses, function(a: any, b: any)
			return a[1] > b[1]
		end)
		for _, m in misses do
			add(m[2], m[3], (10 + m[4] * 0.22) / math.clamp(m[1] / 1.5, 1, 2.2)) -- closer where the ground bends hard
		end
	end

	local model = Instance.new("Model")
	model.Name = "Lawn"
	local pen = Pen.new(model, CFrame.new(0, 0, 0), w.style, random)
	local cells: { [number]: { any } } = {}
	local steepAt = (w.style.terrain.steepAt or 0.8) + 0.1
	local wood = land.wood -- from here on the ground lies under trees
	local tones: { any } = {}
	local grass = pen:look("grass")
	for i, by in { 1, 1, 0.988, 1.012, 0.976 } do
		local look = table.clone(grass)
		look.Color = Pen.shade(grass.Color, by)
		tones[i] = look
	end
	for _, t in mesh.list() do
		local a = { mesh.px[t.a], 0, mesh.pz[t.a] }
		local b = { mesh.px[t.b], 0, mesh.pz[t.b] }
		local c = { mesh.px[t.c], 0, mesh.pz[t.c] }
		a[2], b[2], c[2] = height(a[1], a[3]), height(b[1], b[3]), height(c[1], c[3])
		local mx, mz = (a[1] + b[1] + c[1]) / 3, (a[3] + b[3] + c[3]) / 3
		local ux, uy, uz, vx, vy, vz = b[1] - a[1], b[2] - a[2], b[3] - a[3], c[1] - a[1], c[2] - a[2], c[3] - a[3]
		local nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
		local slope = sqrt(nx * nx + nz * nz) / max(1e-6, abs(ny))
		local look: any
		if slope > steepAt then
			look = "cliff~"
		else
			local tone = floor((0.5 + Shape.noise(mx, mz, 44, 71)) * 5) + 1
			look = tones[math.clamp(tone, 1, 5)]
			if wood and (mx - wood.x) ^ 2 + (mz - wood.z) ^ 2 > wood.r * wood.r and edge(mx, mz) > 14 then
				look = table.clone(look)
				look.Color = Pen.shade(look.Color, 0.8)
			end
		end
		local low = 0.4 -- half the thickness: the upper side is the ground
		Solid.tri(pen, { a[1], a[2] - low, a[3] }, { b[1], b[2] - low, b[3] }, { c[1], c[2] - low, c[3] }, look, 0.8, { grow = 0.08, name = "Lawn", CastShadow = false })
		local det = (b[3] - c[3]) * (a[1] - c[1]) + (c[1] - b[1]) * (a[3] - c[3])
		local one = { a = a, b = b, c = c, det = det }
		for i = floor(min(a[1], b[1], c[1]) / CELL), floor(max(a[1], b[1], c[1]) / CELL) do
			for k = floor(min(a[3], b[3], c[3]) / CELL), floor(max(a[3], b[3], c[3]) / CELL) do
				local at = i * 4096 + k
				cells[at] = cells[at] or {}
				table.insert(cells[at], one)
			end
		end
	end
	model.Parent = w.folders.Ground
	return function(x: number, z: number): number?
		for _, t in cells[floor(x / CELL) * 4096 + floor(z / CELL)] or {} do
			local a, b, c = t.a, t.b, t.c
			local u = ((b[3] - c[3]) * (x - c[1]) + (c[1] - b[1]) * (z - c[3])) / t.det
			local v = ((c[3] - a[3]) * (x - c[1]) + (a[1] - c[1]) * (z - c[3])) / t.det
			if u >= -1e-4 and v >= -1e-4 and u + v <= 1.0001 then
				return u * a[2] + v * b[2] + (1 - u - v) * c[2]
			end
		end
		return nil
	end
end

return Facets

--!strict
-- @part world/terrain | writes and reads the smooth terrain of Roblox as text of bytes, without Studio | needs nothing
--
-- Format: the public description in rbx-dom pull request 444 (docs/smooth-grid.md). A cell is 4 studs wide,
-- a chunk 32 x 32 x 32 cells, stored x fastest, then z, then y.
--
--   local blob, count = Terrain.encode({ lo = { -128, -32, -128 }, hi = { 128, 64, 128 }, water = 0,
--       column = function(x: any, z: any) return height, "Grass", "Rock" end })
--   terrain.SmoothGrid = blob
--
-- The rule that decides how high the ground lies: a cell that is `full` (0..1) puts the surface at
-- MIDDLE OF THE CELL + 4 * full. Measured on 23 December 2026 in three official places (things that stand on flat
-- ground there: 35 of 53 in pirate_island, all of the lowest in surburban, the peak in village) and by rays in a second engine.
-- Whoever writes "bottom of the cell + 4 * full" gets ground that lies 2 studs too high: feet, floors and paths sink.

local Terrain = {}

export type Column = (x: number, z: number) -> (number, string, string?)
export type Spec = {
	lo: { number },
	hi: { number },
	column: Column, -- height of the ground in studs, material on top, material inside
	water: (number | (x: number, z: number) -> number?)?, -- level of the water, or nil for dry land
	crust: number?, -- how thick the top material is, in studs (6)
	carve: ((x: number, y: number, z: number) -> number)?, -- caves: 0 = leave, 1 = empty; y is the middle of a cell
	add: ((x: number, y: number, z: number) -> (number, string?))?, -- things over the ground: arches, overhangs; 0..1
	land: { number }?, -- x0, z0, x1, z1 in studs: outside of it all columns are equal (open sea), which is written much faster
}

local ORDER = {
	"Air", "Water", "Grass", "Slate", "Concrete", "Brick", "Sand", "WoodPlanks", "Rock", "Glacier", "Snow", "Sandstone",
	"Mud", "Basalt", "Ground", "CrackedLava", "Asphalt", "Cobblestone", "Ice", "LeafyGrass", "Salt", "Limestone", "Pavement",
}
local INDEX: { [string]: number } = {}
for i, name in ORDER do
	INDEX[name] = i - 1
end
Terrain.materials = ORDER

local CHUNK, CELL = 32, 4

local function interleaved(dx: number, dy: number, dz: number): string
	-- three big-endian int32 whose bytes are shuffled: x0 y0 z0 x1 y1 z1 ...
	local x, y, z = string.pack(">i4", dx), string.pack(">i4", dy), string.pack(">i4", dz)
	local out = {}
	for i = 1, 4 do
		table.insert(out, string.sub(x, i, i) .. string.sub(y, i, i) .. string.sub(z, i, i))
	end
	return table.concat(out)
end

-- One run of equal cells. solid and water are 0..255; 255 solid means full.
local function run(material: number, solid: number, water: number, count: number): string
	local flag, body = material, ""
	if solid > 0 and solid < 255 then
		flag += 64
		body = string.char(solid)
	end
	if water > 0 then -- cells at the shore carry a water byte and cannot be counted
		return string.rep(string.char(flag + 128) .. body .. "\0" .. string.char(water), count)
	end
	if count > 1 then
		return string.char(flag + 128) .. body .. string.char(count - 1)
	end
	return string.char(flag) .. body
end

local function number(name: string): number
	return INDEX[name] or error(`There is no terrain material "{name}". There are: {table.concat(ORDER, ", ", 2)}`, 0)
end

-- Gives the bytes and how many cells of each material were written.
function Terrain.encode(spec: Spec): (string, { [string]: number })
	local lo, hi, crust = spec.lo, spec.hi, spec.crust or 6
	local x0, y0, z0 = math.floor(lo[1] / CELL), math.floor(lo[2] / CELL), math.floor(lo[3] / CELL)
	local x1, y1, z1 = math.ceil(hi[1] / CELL) - 1, math.ceil(hi[2] / CELL) - 1, math.ceil(hi[3] / CELL) - 1
	local wide = x1 - x0 + 1
	local level, carve, add = spec.water, spec.carve, spec.add

	-- the ground is asked once per column, not once per cell
	local height, top, deep, wet = {}, {}, {}, {}
	for z = z0, z1 do
		for x = x0, x1 do
			local sx, sz = (x + 0.5) * CELL, (z + 0.5) * CELL
			local h, surface, inside = spec.column(sx, sz)
			local i = (z - z0) * wide + (x - x0)
			height[i] = h
			top[i] = number(surface)
			deep[i] = number(inside or surface)
			wet[i] = if type(level) == "function" then level(sx, sz) or -math.huge elseif level then level else -math.huge
		end
	end

	local out, used = { "\1\5" }, table.create(#ORDER, 0)
	local px, py, pz = 0, 0, 0
	local land = spec.land
	local open: { [number]: { any } } = {} -- the bytes of a chunk of open sea, by its height
	for cx = x0 // CHUNK, x1 // CHUNK do
		for cy = y0 // CHUNK, y1 // CHUNK do
			for cz = z0 // CHUNK, z1 // CHUNK do
				local whole = false -- a chunk that lies completely in the open sea
				if land then
					local s = CHUNK * CELL
					local outside = (cx + 1) * s <= land[1] or cx * s >= land[3] or (cz + 1) * s <= land[2] or cz * s >= land[4]
					whole = outside and cx * CHUNK >= x0 and cx * CHUNK + CHUNK - 1 <= x1 and cz * CHUNK >= z0 and cz * CHUNK + CHUNK - 1 <= z1
				end
				local known = if whole then open[cy] else nil
				if known then
					if known[1] ~= "" then
						table.insert(out, interleaved(cx - px, cy - py, cz - pz))
						table.insert(out, known[1])
						px, py, pz = cx, cy, cz
						for m, amount in known[2] do
							used[m] += amount
						end
					end
					continue
				end
				local before = if whole then table.clone(used) else nil
				local body, any = {}, false
				local m0, s0, w0, n = -1, 0, 0, 0
				for y = cy * CHUNK, cy * CHUNK + CHUNK - 1 do
					local middle = (y + 0.5) * CELL
					for z = cz * CHUNK, cz * CHUNK + CHUNK - 1 do
						for x = cx * CHUNK, cx * CHUNK + CHUNK - 1 do
							local m, s, w = 0, 0, 0
							if y >= y0 and y <= y1 and z >= z0 and z <= z1 and x >= x0 and x <= x1 then
								local i = (z - z0) * wide + (x - x0)
								local over = height[i] - middle -- studs of ground above the middle of the cell
								local full = if over >= CELL then 1 elseif over <= 0 then 0 else over / CELL
								m = if over > crust then deep[i] else top[i]
								if carve and full > 0 then
									full = math.min(full, 1 - carve((x + 0.5) * CELL, middle, (z + 0.5) * CELL))
								end
								if add then
									local more, material = add((x + 0.5) * CELL, middle, (z + 0.5) * CELL)
									if more > full then
										full = more
										m = if material then number(material) else deep[i]
									end
								end
								s = if full >= 1 then 255 elseif full <= 0 then 0 else math.clamp(math.floor(full * 256 + 0.5) - 1, 0, 255)
								local pool = wet[i] - middle
								w = if pool >= CELL then 255 elseif pool <= 0 then 0 else math.clamp(math.floor(pool * 64 + 0.5) - 1, 0, 255)
								if s < 4 then -- a sliver of ground makes dirty edges: water or air instead
									m, s, w = if w > 0 then 1 else 0, w, 0
								elseif s == 255 or w <= s then
									w = 0
								end
								if m > 0 then
									any = true
									used[m + 1] += 1
								end
							end
							if m == m0 and s == s0 and w == w0 and n < 256 then
								n += 1
							else
								if n > 0 then
									table.insert(body, run(m0, s0, w0, n))
								end
								m0, s0, w0, n = m, s, w, 1
							end
						end
					end
				end
				local bytes = ""
				if any then
					table.insert(body, run(m0, s0, w0, n))
					bytes = table.concat(body)
					table.insert(out, interleaved(cx - px, cy - py, cz - pz))
					table.insert(out, bytes)
					px, py, pz = cx, cy, cz
				end
				if before then
					local more = {}
					for m, amount in used do
						more[m] = amount - before[m]
					end
					open[cy] = { bytes, more }
				end
			end
		end
	end
	local count = {}
	for i, amount in used do
		if amount > 0 then
			count[ORDER[i]] = amount
		end
	end
	return table.concat(out), count
end

-- Calls visit(x, y, z, material, solid 0..1, water 0..1) for every cell that is not air. x, y, z count cells.
function Terrain.decode(blob: string, visit: (number, number, number, string, number, number) -> ()): number
	assert(string.byte(blob, 1) == 1 and string.byte(blob, 2) == 5, "unknown terrain version")
	local at, chunks = 3, 0
	local cx, cy, cz = 0, 0, 0
	while at <= #blob do
		local raw = string.sub(blob, at, at + 11)
		at += 12
		local function axis(i: number): number
			local bytes = string.sub(raw, i, i) .. string.sub(raw, i + 3, i + 3) .. string.sub(raw, i + 6, i + 6) .. string.sub(raw, i + 9, i + 9)
			return (string.unpack(">i4", bytes) :: any)
		end
		cx, cy, cz = cx + axis(1), cy + axis(2), cz + axis(3)
		local i = 0
		while i < CHUNK * CHUNK * CHUNK do
			local flag = string.byte(blob, at)
			at += 1
			local m, solid, water, count = flag % 64, 255, 0, 1
			if flag % 128 >= 64 then
				solid = string.byte(blob, at)
				at += 1
			end
			if flag >= 128 then
				local c = string.byte(blob, at)
				at += 1
				if c == 0 then
					water = string.byte(blob, at)
					at += 1
				else
					count = c + 1
				end
			end
			if m > 0 then
				for k = i, i + count - 1 do
					local x, z, y = k % CHUNK, (k // CHUNK) % CHUNK, k // (CHUNK * CHUNK)
					visit(cx * CHUNK + x, cy * CHUNK + y, cz * CHUNK + z, ORDER[m + 1] or ("#" .. m), (solid + 1) / 256, if water > 0 then (water + 1) / 256 else 0)
				end
			end
			i += count
		end
		assert(i == CHUNK * CHUNK * CHUNK, "a run crosses the end of a chunk")
		chunks += 1
	end
	return chunks
end

return Terrain

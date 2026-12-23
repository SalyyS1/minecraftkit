--!strict
-- @part world/check | looks at a finished world and says in sentences what a player would dislike, and where | needs world/base
--
--   local rows = w:check()        -- w:save() does it by itself and prints what is not "ok"
--   { name = "floats", state = "bad", say = "The bench at 12, -30 hangs 0.8 studs in the air.", place = { 12, 4, -30 }, ["do"] = "Leave y away..." }
--
-- state   ok    looked at, nothing found          look  a person should look at a picture of that place
--         bad   players will see it               every row with state "look" or "bad" has a sentence that starts with the thing
--
-- What it finds: things in the air or in the ground, faces in one plane that flicker, bare walls, doors and steps of the
-- wrong size, no landmark, no goal in the first view, an open edge of the world, equal copies side by side, colours outside
-- the style, too much neon, too many parts and lights, blocked or steep ways, a bad spawn, a world without movement.
-- What it cannot find: whether it is beautiful. Look at the pictures of `rbx look` as well.

local roblox: any = require("@lune/roblox")
local Shape = require("./base/shape")

local Vector3 = roblox.Vector3 :: any

local Check = {}

export type Row = { name: string, state: string, say: string, place: { number }?, ["do"]: string? }

local abs, max, min, floor, sqrt, huge = math.abs, math.max, math.min, math.floor, math.sqrt, math.huge

local LIMIT = {
	air = 0.3, -- studs under a thing before it hangs
	deep = 0.4, -- share of the height that may be in the ground
	flat = 0.02, -- two faces closer than this flicker
	flatArea = 1, -- smallest common area that counts, in square studs
	neon = 0.05, neonStyle = { neon = 0.12, orbit = 0.1, lantern = 0.07 }, -- share of the visible surface without the ground
	strong = 0.12, strongStyle = { sunny = 0.75, neon = 0.3, orbit = 0.3 }, -- share of very strong colours
	stray = 0.04, -- share of colours that are not in the style
	parts = 6000, partsMax = 15000, lights = 160, shadows = 12, near = 3600, -- near: parts within 100 studs of one place
	door = { 7, 11 }, step = 1.15, way = 7.5, steep = 0.62,
}
Check.limits = LIMIT

local function name(item: any): string
	return string.lower((string.gsub(item.id, "%-", " ")))
end

local function at(x: number, z: number): string
	return `{floor(x + 0.5)}, {floor(z + 0.5)}`
end

-- ----------------------------------------------------------------------------------------------- facts

type Fact = {
	part: any, item: any, name: string, folder: string, cf: any, sx: number, sy: number, sz: number, x: number, y: number, z: number, r: number,
	kind: string, seen: boolean, solid: boolean, color: any, material: string, clear: number,
	ex: number, ey: number, ez: number,
}

-- Most parts are simply called Part, so a message says what they look like: "a wood part".
local PLAIN = { Part = true, Wedge = true, CornerWedge = true, MeshPart = true, Truss = true }
local function called(part: any): string
	if not PLAIN[part.Name] then
		return part.Name
	end
	local of = string.lower((string.gsub(part.Material.Name, "(%l)(%u)", "%1 %2")))
	return `{if string.find(of, "^[aeiou]") then "an" else "a"} {of} {if part.Name == "Wedge" or part.Name == "CornerWedge" then "wedge" else "part"}`
end

local function collect(w: any): { Fact }
	local owner = {}
	for _, item in w.items do
		owner[item.model] = item
	end
	local facts = {}
	local function walk(parent: any, folder: string, item: any)
		for _, child in parent:GetChildren() do
			if child:IsA("BasePart") then
				local class = child.ClassName
				local kind = if class == "WedgePart" then "wedge" elseif class == "CornerWedgePart" then "corner" elseif class == "Part" then string.lower(child.Shape.Name) else "block"
				if class == "MeshPart" or child:FindFirstChildWhichIsA("DataModelMesh") then -- its box has faces, the shape in it has none
					kind = "round"
				end
				local cf, size = child.CFrame, child.Size
				local x, y, z, a, b, c, d, e, f, g, h, i = cf:GetComponents()
				local sx, sy, sz = size.X / 2, size.Y / 2, size.Z / 2
				local clear = child.Transparency or 0
				table.insert(facts, {
					part = child, item = item, name = called(child), folder = folder, cf = cf, sx = sx, sy = sy, sz = sz, x = x, y = y, z = z, r = sqrt(sx * sx + sy * sy + sz * sz),
					kind = kind, seen = clear < 0.95, solid = child.CanCollide, color = child.Color, material = child.Material.Name, clear = clear,
					ex = abs(a) * sx + abs(b) * sy + abs(c) * sz, ey = abs(d) * sx + abs(e) * sy + abs(f) * sz, ez = abs(g) * sx + abs(h) * sy + abs(i) * sz,
				})
			end
			walk(child, folder, owner[child] or item)
		end
	end
	for folder, root in w.folders do
		if folder ~= "Marks" then
			walk(root, folder, nil)
		else
			for _, child in root:GetChildren() do
				if owner[child] then
					walk(child, "Marks", owner[child])
				end
			end
		end
	end
	return facts
end
Check.collect = collect

-- Buckets of 16 studs, so that only neighbours are compared.
local CELL = 16
local function grid(facts: { Fact }): { [string]: { Fact } }
	local cells = {}
	for _, f in facts do
		if f.r < 200 then
			for i = floor((f.x - f.ex) / CELL), floor((f.x + f.ex) / CELL) do
				for k = floor((f.z - f.ez) / CELL), floor((f.z + f.ez) / CELL) do
					local key = i .. ":" .. k
					local list = cells[key]
					if not list then
						list = {}
						cells[key] = list
					end
					table.insert(list, f)
				end
			end
		end
	end
	return cells
end

-- Is the point inside of this part? `grow` makes the part a little larger.
local function inside(f: Fact, x: number, y: number, z: number, grow: number): boolean
	if abs(x - f.x) > f.ex + grow or abs(y - f.y) > f.ey + grow or abs(z - f.z) > f.ez + grow then
		return false
	end
	local p = f.cf:PointToObjectSpace(Vector3.new(x, y, z))
	if abs(p.X) > f.sx + grow or abs(p.Y) > f.sy + grow or abs(p.Z) > f.sz + grow then
		return false
	end
	if f.kind == "wedge" then
		return p.Y / f.sy <= p.Z / f.sz + grow / f.sy
	elseif f.kind == "cylinder" then
		return p.Y * p.Y + p.Z * p.Z <= (f.sy + grow) ^ 2
	elseif f.kind == "ball" or f.kind == "round" then
		return (p.X / f.sx) ^ 2 + (p.Y / f.sy) ^ 2 + (p.Z / f.sz) ^ 2 <= 1 + grow / f.r
	elseif f.kind == "corner" then
		return p.Y / f.sy <= min(p.X / f.sx, -p.Z / f.sz)
	end
	return true
end

-- The parts in the drawers under a line: far fewer than all of them.
local function along(cells: { [string]: { Fact } }, a: { number }, b: { number }): { Fact }
	local list, seen, last = {}, {}, ""
	local dx, dz = b[1] - a[1], b[3] - a[3]
	local n = max(1, math.ceil(sqrt(dx * dx + dz * dz) / 7))
	for i = 0, n do
		local key = floor((a[1] + dx * i / n) / CELL) .. ":" .. floor((a[3] + dz * i / n) / CELL)
		if key ~= last then
			last = key
			for _, f in cells[key] or {} do
				if not seen[f] then
					seen[f] = true
					table.insert(list, f)
				end
			end
		end
	end
	return list
end

-- Does a straight line hit something solid or opaque? Gives the thing that is in the way.
-- With `cells` (the drawers of all parts) only the parts under the line are asked.
local function blocked(w: any, all: { Fact }, a: { number }, b: { number }, skip: any, sight: boolean, cells: { [string]: { Fact } }?): any
	local facts = if cells then along(cells, a, b) else all
	local dx, dy, dz = b[1] - a[1], b[2] - a[2], b[3] - a[3]
	local long = sqrt(dx * dx + dy * dy + dz * dz)
	if long < 0.1 then
		return nil
	end
	local ux, uy, uz = dx / long, dy / long, dz / long
	local best, hit = long, nil
	for _, f in facts do
		if f.item ~= skip and (if sight then f.clear < 0.5 else f.solid) and f.folder ~= "Marks" and f.folder ~= "Ground" then
			local px, py, pz = f.x - a[1], f.y - a[2], f.z - a[3]
			local t = px * ux + py * uy + pz * uz
			if t > -f.r and t < best + f.r then
				local d2 = px * px + py * py + pz * pz - t * t
				if d2 < f.r * f.r then
					-- the ray in the space of the box
					local o = f.cf:PointToObjectSpace(Vector3.new(a[1], a[2], a[3]))
					local v = f.cf:VectorToObjectSpace(Vector3.new(ux, uy, uz))
					local t0, t1 = 0, best
					local function slab(p: number, q: number, s: number): boolean
						if abs(q) < 1e-9 then
							return abs(p) <= s
						end
						local u0, u1 = (-s - p) / q, (s - p) / q
						if u0 > u1 then
							u0, u1 = u1, u0
						end
						t0, t1 = max(t0, u0), min(t1, u1)
						return t0 <= t1
					end
					if slab(o.X, v.X, f.sx) and slab(o.Y, v.Y, f.sy) and slab(o.Z, v.Z, f.sz) and t0 < best then
						best, hit = t0, f
					end
				end
			end
		end
	end
	if w.ground then
		local step = 5
		for t = step, best - step, step do
			if w.ground:height(a[1] + ux * t, a[3] + uz * t) > a[2] + uy * t + 0.3 then
				return "the ground"
			end
		end
	end
	return hit
end

-- Is this place inside of a hall, corridor or module?
local function inRoom(w: any, x: number, z: number): boolean
	for _, item in w.items do
		if item.room and Shape.toRect(x, z, item.x, item.z, (item.box[2] - item.box[1]) / 2, (item.box[6] - item.box[5]) / 2, item.turn) < 0 then
			return true
		end
	end
	return false
end

-- ----------------------------------------------------------------------------------------------- the checks
-- Each gets (w, facts, cells, add) and calls add(state, sentence, place, what to do). No call means ok.

local CHECKS: { { any } } = {}
local function check(id: string, good: string, run: (any, { Fact }, { [string]: { Fact } }, (string, string, { number }?, string?) -> ()) -> ())
	table.insert(CHECKS, { id, good, run })
end

check("floats", "Everything stands on something.", function(w: any, facts: any, cells: any, add: any)
	local low: { [any]: { Fact } } = {}
	local placed: { [any]: { Fact } } = {} -- things whose height was written by hand
	for _, f in facts do
		local item = f.item
		if item and not item.air and not item.line and item.auto and f.clear < 0.95 then
			low[item] = low[item] or {}
			table.insert(low[item], f)
		elseif item and item.given and not item.hangs and not item.line and f.clear < 0.95 then
			placed[item] = placed[item] or {}
			table.insert(placed[item], f)
		end
	end
	for item, list in placed do
		local foot = huge
		for _, f in list do
			foot = min(foot, f.y - f.ey)
		end
		local ground = w:height(item.x, item.z)
		local held, gap = false, huge
		for _, f in list do
			if f.y - f.ey < foot + 0.4 then
				local below = w:height(f.x, f.z)
				if below then
					gap = min(gap, foot - below)
				end
				for _, other in cells[floor(f.x / CELL) .. ":" .. floor(f.z / CELL)] or {} do
					held = held or (other.item ~= item and other.solid and inside(other, f.x, foot - 0.12, f.z, 0.1))
				end
			end
		end
		local water = w.ground and w.ground.water
		if water and foot < water - 0.8 then
			held = true -- it stands in the sea; nobody looks under it
		end
		if not held and gap > LIMIT.air + (item.raised or 0) and gap < huge then
			add("bad", string.format("The %s at %s hangs %.1f studs in the air.", name(item), at(item.x, item.z), gap), { item.x, item.y, item.z }, "Leave y away so that it finds the ground, or put something under it.")
		elseif ground and item.high > 1.2 and ground - foot > max(1, item.high * LIMIT.deep) then
			add("bad", string.format("The %s at %s is %.1f studs deep in the ground.", name(item), at(item.x, item.z), ground - foot), { item.x, item.y, item.z }, "Leave y away so that it finds the ground.")
		end
	end
	for item, list in low do
		local foot = huge
		for _, f in list do
			foot = min(foot, f.y - f.ey)
		end
		-- all parts that touch down, and the ground below them
		local gap, deep, count = huge, -huge, 0
		local worst, wx, wz = 0, item.x, item.z
		for _, f in list do
			if f.y - f.ey < foot + 0.5 then
				local ground = w:height(f.x, f.z)
				if ground then
					count += 1
					local air = f.y - f.ey - ground
					gap = min(gap, air)
					deep = max(deep, -air)
					if air > worst then
						worst, wx, wz = air, f.x, f.z
					end
				end
			end
		end
		if count > 0 then
			if gap > LIMIT.air + (item.raised or 0) and not item.pass then
				add("bad", string.format("The %s at %s hangs %.1f studs in the air.", name(item), at(item.x, item.z), gap), { item.x, item.y, item.z }, "Leave y away so that it finds the ground, or give it a sink.")
			elseif worst > 1.2 + (item.raised or 0) * 1.5 and not item.plant and item.folder ~= "Marks" then
				add("look", string.format("The %s at %s stands on a slope: one side hangs %.1f studs in the air.", name(item), at(item.x, item.z), worst), { wx, item.y, wz }, `w:level(\{ x = {floor(item.x)}, z = {floor(item.z)}, w = ..., d = ... }) before it is put, or another place.`)
			end
		end
		local ground = w:height(item.x, item.z)
		if ground and item.high > 1.2 then
			local buried = ground - item.y - item.sink
			if buried > max(1, item.high * LIMIT.deep) then
				add("bad", string.format("The %s at %s is %.1f studs deep in the ground.", name(item), at(item.x, item.z), buried), { item.x, item.y, item.z }, "Leave y away so that it finds the ground.")
			end
		end
	end
end)

-- The flat faces of a part: point, outward direction, the two directions along the face with their half lengths.
local function faces(f: Fact): { { any } }
	local cf = f.cf
	local r, u, l = cf.RightVector, cf.UpVector, cf.LookVector
	local list = {}
	local function face(n: any, half: number, a: any, ha: number, b: any, hb: number)
		table.insert(list, { n.X, n.Y, n.Z, f.x + n.X * half, f.y + n.Y * half, f.z + n.Z * half, a, ha, b, hb })
	end
	if f.kind == "block" then
		face(r, f.sx, u, f.sy, l, f.sz)
		face(-r, f.sx, u, f.sy, l, f.sz)
		face(u, f.sy, r, f.sx, l, f.sz)
		face(-u, f.sy, r, f.sx, l, f.sz)
		face(l, f.sz, r, f.sx, u, f.sy)
		face(-l, f.sz, r, f.sx, u, f.sy)
	elseif f.kind == "cylinder" then -- the caps, as the square inside the circle
		face(r, f.sx, u, f.sy * 0.7, l, f.sz * 0.7)
		face(-r, f.sx, u, f.sy * 0.7, l, f.sz * 0.7)
	elseif f.kind == "wedge" then
		face(-u, f.sy, r, f.sx, l, f.sz)
		face(-l, f.sz, r, f.sx, u, f.sy)
	end
	return list
end

check("flicker", "No two faces lie in one plane.", function(w: any, facts: any, cells: any, add: any)
	-- faces are sorted into drawers by direction and distance from the middle of the world
	local drawers: { [string]: { any } } = {}
	local function key(n: number): number
		return floor(n * 50 + 0.5)
	end
	for _, f in facts do
		if f.seen and f.clear < 0.9 and (not f.item or f.item.id ~= "clouds") and f.r < 1000 then
			for _, face in faces(f) do
				local off = face[1] * face[4] + face[2] * face[5] + face[3] * face[6]
				if face[8] > 0.12 and face[10] > 0.12 then
					local k = key(face[1]) .. "," .. key(face[2]) .. "," .. key(face[3]) .. "," .. floor(off / 0.05)
					drawers[k] = drawers[k] or {}
					table.insert(drawers[k], { f, face, off })
				end
			end
		end
	end
	local found: { [string]: any } = {}
	local order = {}
	for _, list in drawers do
		if #list > 1 and #list < 400 then
			for i = 1, #list do
				local a = list[i]
				for k = i + 1, #list do
					local b = list[k]
					local fa, fb = a[1], b[1]
					local leaves = fa.item == fb.item and fa.folder == "Plants" and fa.name == fb.name -- two leaves of one crown: nobody sees it
					if not leaves and abs(a[3] - b[3]) < LIMIT.flat and (fa.material ~= fb.material or abs(fa.color.R - fb.color.R) + abs(fa.color.G - fb.color.G) + abs(fa.color.B - fb.color.B) > 0.06) then
						if abs(fa.x - fb.x) < fa.r + fb.r and abs(fa.y - fb.y) < fa.r + fb.r and abs(fa.z - fb.z) < fa.r + fb.r then
							-- common area: the second face measured along the axes of the first
							local p, q = a[2], b[2]
							local dx, dy, dz = q[4] - p[4], q[5] - p[5], q[6] - p[6]
							local function axis(v: any, half: number): (number, number)
								local middle = dx * v.X + dy * v.Y + dz * v.Z
								local reach = abs(q[7].X * v.X + q[7].Y * v.Y + q[7].Z * v.Z) * q[8] + abs(q[9].X * v.X + q[9].Y * v.Y + q[9].Z * v.Z) * q[10]
								return max(-half, middle - reach), min(half, middle + reach)
							end
							local a0, a1 = axis(p[7], p[8])
							local b0, b1 = axis(p[9], p[10])
							local area = max(0, a1 - a0) * max(0, b1 - b0)
							if a1 - a0 > 0.08 and b1 - b0 > 0.08 and area > LIMIT.flatArea then
								-- hidden under something else? Then nobody sees it.
								local s, t = (a0 + a1) / 2, (b0 + b1) / 2
								local x, y, z = p[4] + p[7].X * s + p[9].X * t + p[1] * 0.06, p[5] + p[7].Y * s + p[9].Y * t + p[2] * 0.06, p[6] + p[7].Z * s + p[9].Z * t + p[3] * 0.06
								local hidden = false
								for _, other in cells[floor(x / CELL) .. ":" .. floor(z / CELL)] or {} do
									if other ~= fa and other ~= fb and other.clear < 0.4 and inside(other, x, y, z, 0) then
										hidden = true
										break
									end
								end
								if not hidden and p[2] < -0.7 then -- the underside of something that stands: nobody sees it
									local ground = w:height(x, z)
									local item = fa.item or fb.item
									hidden = fa.folder == "Ground" or (ground ~= nil and y - ground < 1.2) or (item ~= nil and y - item.y < 1)
								end
								if not hidden then
									local item = fa.item or fb.item
									local id = (if item then item.id .. item.x .. ":" .. item.z else "ground") .. fa.name .. fb.name
									if not found[id] then
										found[id] = { area = 0, item = item, a = fa.name, b = fb.name, x = x, y = y, z = z, n = 0 }
										table.insert(order, found[id])
									end
									found[id].area += area
									found[id].n += 1
								end
							end
						end
					end
				end
			end
		end
	end
	table.sort(order, function(a: any, b: any)
		return a.area > b.area
	end)
	for _, one in order do
		add(if one.area > 6 then "bad" else "look", string.format("%s at %s, height %.1f: %s lie in one plane (%.1f square studs) and will flicker.", if one.item then "The " .. name(one.item) else "The ground", at(one.x, one.z), one.y, if one.a ~= one.b then `{one.a} and {one.b}` elseif string.find(one.a, "^an? ") then `two {string.gsub(one.a, "^an? ", "")}s` else `two parts called {one.a}`, one.area), { one.x, one.y, one.z }, "Move one of the two by 0.05 studs.")
	end
end)

-- Places from which players look: the spawn, the cameras, and every way at the height of the eyes.
local function stands(w: any): { { number } }
	local list = {}
	if w.start then
		table.insert(list, { w.start.x, w.start.y + 5, w.start.z })
	end
	for _, view in w.views do
		table.insert(list, view.eye)
	end
	for _, way in w.ways do
		for s = 0, way.way.long, 18 do
			local x, z = way.way:at(s)
			table.insert(list, { x, (w:height(x, z) or 0) + 5, z })
		end
	end
	return list
end

check("bare walls", "Every large wall that players see has something on it.", function(w: any, facts: any, cells: any, add: any)
	local eyes = stands(w)
	for _, f in facts do
		if f.item and f.kind == "block" and f.seen and f.clear < 0.3 and f.folder == "Buildings" and f.sy * 2 > 8 and f.cf.UpVector.Y > 0.99 and f.material ~= "Glass" then
			for _, one in { { f.cf.RightVector, f.sx, f.cf.LookVector, f.sz }, { -f.cf.RightVector, f.sx, f.cf.LookVector, f.sz }, { f.cf.LookVector, f.sz, f.cf.RightVector, f.sx }, { -f.cf.LookVector, f.sz, f.cf.RightVector, f.sx } } do
				local n, half, along, wide = one[1], one[2], one[3], one[4]
				-- only the side that looks away from the middle of the thing: nobody stands in closed upper floors
				local out = (f.x + n.X * half - f.item.x) * n.X + (f.z + n.Z * half - f.item.z) * n.Z
				if wide * 2 > 22 and half > 0.2 and out > 0 then
					-- count what stands out in front of this face; look at five points whether it can be seen at all
					local px, py, pz = f.x + n.X * half, f.y, f.z + n.Z * half
					local open, things = 0, 0
					for i = -2, 2 do
						local x, z = px + n.X * 1.2 + along.X * wide * i * 0.38, pz + n.Z * 1.2 + along.Z * wide * i * 0.38
						local free = true
						for _, other in cells[floor(x / CELL) .. ":" .. floor(z / CELL)] or {} do
							if other ~= f and other.clear < 0.4 and other.r > 6 and inside(other, x, py, z, 0) then
								free = false
								break
							end
						end
						open += if free then 1 else 0
					end
					if open >= 3 then
						local seen = {}
						for i = floor((px - abs(along.X) * wide - 3) / CELL), floor((px + abs(along.X) * wide + 3) / CELL) do
							for k = floor((pz - abs(along.Z) * wide - 3) / CELL), floor((pz + abs(along.Z) * wide + 3) / CELL) do
								for _, other in cells[i .. ":" .. k] or {} do
									if other ~= f and not seen[other] and other.seen then
										seen[other] = true
										local dx, dz = other.x - px, other.z - pz
										local out = dx * n.X + dz * n.Z
										local reach = abs(n.X) * other.ex + abs(n.Z) * other.ez
										if out + reach > 0.08 and out - reach < 1.6 and abs(dx * along.X + dz * along.Z) < wide and abs(other.y - py) < f.sy + other.ey then
											things += 1
										end
									end
								end
							end
						end
						local seen_from = things < 3 and not f.item.room
						if seen_from and #eyes > 0 then -- does anybody ever stand where it can be seen?
							seen_from = false
							local mark = { px + n.X * 0.6, py, pz + n.Z * 0.6 }
							local near: { any } = {}
							for _, eye in eyes do
								table.insert(near, { (eye[1] - px) ^ 2 + (eye[3] - pz) ^ 2, eye })
							end
							table.sort(near, function(p: any, q: any)
								return p[1] < q[1]
							end)
							for i = 1, min(9, #near) do
								local eye = near[i][2]
								local dx, dy, dz = eye[1] - mark[1], eye[2] - mark[2], eye[3] - mark[3]
								local long = sqrt(dx * dx + dy * dy + dz * dz)
								if long < 130 and (dx * n.X + dz * n.Z) / long > 0.2 and not blocked(w, facts, eye, mark, nil, true, cells) then
									seen_from = true
									break
								end
							end
						end
						if seen_from then
							add("look", string.format("The %s at %s has a bare wall %.0f studs wide and %.0f high.", name(f.item), at(px, pz), wide * 2, f.sy * 2), { px, py, pz }, "Turn that side away, or put something in front: vines, crates, a banner, a tree.")
						end
					end
				end
			end
		end
	end
end)

check("sizes", "Doors, steps and ways fit a body.", function(w: any, facts: any, _: any, add: any)
	for _, f in facts do
		if f.name == "Leaf" and f.item and f.part.Parent:HasTag("Door") then
			local high = f.sy * 2
			if high < LIMIT.door[1] or high > LIMIT.door[2] + 2.4 then
				add("bad", string.format("The door of the %s at %s is %.1f studs high; bodies need 7.8 to 10.", name(f.item), at(f.x, f.z), high), { f.x, f.y, f.z }, "Leave scale at 1 for houses; use w, d and floors for another size.")
			end
		elseif f.name == "Step" and f.item and f.cf.UpVector.Y > 0.99 and f.item.scale and f.item.scale > 1.45 then
			add("look", string.format("The steps of the %s at %s are scaled to %.1f and too high to walk.", name(f.item), at(f.x, f.z), f.item.scale), { f.x, f.y, f.z }, "Use the option high instead of scale.")
		end
	end
	for _, way in w.ways do
		if way.main and way.width < LIMIT.way then
			local x, z = way.way:at(way.way.long / 2)
			add("look", string.format("The way at %s is %.1f studs wide; two players pass each other at 10.", at(x, z), way.width), { x, 0, z }, "width = 10 to 16 for main ways, or main = false for a side path.")
		end
	end
end)

-- one walks through these, or around them without noticing
local OPEN: { [string]: boolean } = { gate = true, arch = true, finish = true, ["space-door"] = true, person = true, sheep = true, hall = true, corridor = true, module = true, checkpoint = true, dock = true, bridge = true }

check("ways", "The ways are free and not too steep.", function(w: any, facts: any, cells: any, add: any)
	for _, way in w.ways do
		if way.main and way.kind ~= "bridge" then
			local told = {}
			local steepAt, steepest = nil, 0
			for s = 2, way.way.long - 2, 4 do
				local x, z = way.way:at(s)
				local ground = w:height(x, z)
				if ground then
					local x2, z2 = way.way:at(min(s + 4, way.way.long))
					local next = w:height(x2, z2) or ground
					local rise = abs(next - ground) / 4
					if rise > steepest then
						steepest, steepAt = rise, { x, ground, z }
					end
					for _, f in cells[floor(x / CELL) .. ":" .. floor(z / CELL)] or {} do
						if f.solid and f.folder ~= "Ground" and f.folder ~= "Paths" and f.item and not told[f.item] and not OPEN[f.item.id] then
							if f.y + f.ey > ground + 1.4 and f.y - f.ey < ground + 5.5 and (inside(f, x, ground + 2.6, z, 1) or inside(f, x, ground + 4.4, z, 1)) then
								told[f.item] = true
								add("bad", string.format("The %s at %s stands in the middle of the way.", name(f.item), at(x, z)), { x, ground, z }, "Move it to the side of the way.")
							end
						end
					end
				end
			end
			if steepest > LIMIT.steep and steepAt then
				add("look", string.format("The way climbs steeply at %s (%.0f degrees).", at(steepAt[1], steepAt[3]), math.deg(math.atan(steepest))), steepAt, "Lead it around the hill, or put stairs there.")
			end
		end
	end
end)

check("spawn", "Players start on free ground.", function(w: any, facts: any, _: any, add: any)
	local s = w.start
	if not s then
		add("bad", "There is no spawn: players would fall from the sky at 0, 0.", nil, "w:spawn{ x = 0, z = 0, turn = 180 }")
		return
	end
	local ground = w:height(s.x, s.z)
	if not ground then
		add("bad", `There is no ground under the spawn at {at(s.x, s.z)}.`, { s.x, s.y, s.z }, "Move the spawn onto a plate or the land.")
		return
	end
	if w.ground and w.ground.water and ground < w.ground.water + 0.4 then
		add("bad", `The spawn at {at(s.x, s.z)} lies in the water.`, { s.x, ground, s.z }, "Move it to the shore or the dock.")
	end
	for _, f in facts do
		if f.solid and f.item and abs(f.x - s.x) < f.ex + 3 and abs(f.z - s.z) < f.ez + 3 and f.y - f.ey < s.y + 6 and f.y + f.ey > s.y + 1 then
			for _, p in { { 0, 0 }, { 2.5, 0 }, { -2.5, 0 }, { 0, 2.5 }, { 0, -2.5 } } do
				if inside(f, s.x + p[1], s.y + 3, s.z + p[2], 0.2) then
					add("bad", `Players start inside of the {name(f.item)} at {at(s.x, s.z)}.`, { s.x, s.y, s.z }, "Give the spawn a free circle of 8 studs.")
					return
				end
			end
		end
	end
end)

check("landmark", "One landmark stands high over its surroundings.", function(w: any, _: any, _: any, add: any)
	local mark = w.landmark
	if not mark then
		add("bad", "No piece is the landmark: from far away nothing tells players where the middle is.", nil, 'Give the highest building landmark = true, for example w:put("lighthouse", { x = ..., z = ..., landmark = true }).')
		return
	end
	local highs = {}
	for _, item in w.items do
		if item ~= mark and (item.folder == "Buildings" or item.plant) and item.high > 7 and (item.x - mark.x) ^ 2 + (item.z - mark.z) ^ 2 < 170 ^ 2 then
			table.insert(highs, item.high)
		end
	end
	local room = inRoom(w, mark.x, mark.z)
	if #highs > 2 and not room then -- inside of a hall the roof sets the height
		table.sort(highs)
		local usual = highs[floor(#highs / 2) + 1]
		local top = mark.y + mark.high - (w.start and w.start.y or 0)
		if top < usual * 1.7 then
			add("look", string.format("The landmark (%s) rises %.0f studs over the spawn, the things around it are %.0f high. It should be about three times as high.", name(mark), top, usual), { mark.x, mark.y, mark.z }, "Put it on a hill, give it more height, or lower its neighbours.")
		end
	end
end)

check("first view", "The first view shows the goal and a way to it.", function(w: any, facts: any, _: any, add: any)
	local s, mark = w.start, w.landmark
	if not s or not mark then
		return
	end
	local eye = { s.x, (w:height(s.x, s.z) or s.y) + 5, s.z }
	local top = { mark.x, mark.y + mark.high * 0.82, mark.z }
	local dx, dz = mark.x - s.x, mark.z - s.z
	local far = sqrt(dx * dx + dz * dz)
	if far > 25 then
		local a = math.deg(math.atan2(dx, dz))
		local off = abs((a - s.turn + 540) % 360 - 180)
		if off > 48 then
			add("bad", string.format("Players start with their back to the landmark (%.0f degrees to the side).", off), eye, `w:spawn\{ ..., face = \{ {floor(mark.x)}, {floor(mark.z)} } }`)
		else
			local wall = blocked(w, facts, eye, top, mark, true)
			for _, share in { 0.95, 0.6, 0.35, 0.18 } do
				wall = wall and blocked(w, facts, eye, { mark.x, mark.y + mark.high * share, mark.z }, mark, true)
			end
			if wall then
				local what = if type(wall) == "table" then (if wall.item then `the {name(wall.item)} at {at(wall.x, wall.z)}` else "something") else "a hill"
				add("bad", `From the spawn {what} hides the landmark ({name(mark)}).`, eye, "Move one of them, or keep the line free with w:sight(spawn, landmark) before you scatter trees.")
			end
		end
		local share = math.deg(math.atan(mark.high / far)) / 70
		if share < 0.09 then
			add("look", string.format("The landmark fills only %.0f percent of the first picture.", share * 100), eye, "Bring the spawn nearer or make the landmark higher.")
		end
	end
	-- a way that starts near the spawn and leads on
	local near = huge
	for _, way in w.ways do
		near = min(near, (way.way:distance(s.x, s.z)) - way.width / 2)
	end
	for _, deck in w.decks do
		if deck.strip then
			near = min(near, (deck.strip:distance(s.x, s.z)) - deck.half)
		end
	end
	local room = inRoom(w, s.x, s.z) -- inside of buildings the rooms and doors lead
	if near > 16 and not room then
		add("look", "No way starts near the spawn: new players do not know where to walk.", eye, "Begin a w:path within 10 studs of the spawn and lead it towards the landmark.")
	end
end)

check("edge", "Nobody sees where the world ends.", function(w: any, facts: any, cells: any, add: any)
	local s = w.start or { x = 0, z = 0, y = 0 }
	local ring = false
	for _, item in w.items do
		if item.folder == "Ground" and item.air and item.id ~= "clouds" and item.id ~= "planet" then
			ring = true
		end
	end
	local floating = false
	for _, deck in w.decks do
		floating = floating or deck.under == "cliff" or (deck.rim and w.style.id == "orbit") or deck.room
	end
	local sea = w.ground and w.ground.water and w.ground.sea >= math.max(w.ground.size[1], w.ground.size[2]) + 300
	if ring or sea or floating then
		return
	end
	local size = if w.ground then w.ground.size else w:reach()
	local eye = { s.x, (w:height(s.x, s.z) or 0) + 5, s.z }
	local open = {}
	local names = { "south", "south-east", "east", "north-east", "north", "north-west", "west", "south-west" }
	for i = 0, 23 do
		local a = i * math.pi / 12
		local ux, uz = math.sin(a), math.cos(a)
		local far = min(if abs(ux) > 1e-6 then ((if ux > 0 then size[1] / 2 else -size[1] / 2) - s.x) / ux else huge, if abs(uz) > 1e-6 then ((if uz > 0 then size[2] / 2 else -size[2] / 2) - s.z) / uz else huge)
		local hit = blocked(w, facts, eye, { eye[1] + ux * far, eye[2] + 2, eye[3] + uz * far }, nil, true, cells)
		if not hit then
			table.insert(open, names[floor(i / 3 + 0.5) % 8 + 1])
		end
	end
	if #open > 4 then
		local seen, list = {}, {}
		for _, one in open do
			if not seen[one] then
				seen[one] = true
				table.insert(list, one)
			end
		end
		add("bad", `Looking to the {table.concat(list, ", ")} from the spawn one sees where the world ends.`, eye, 'w:put("backdrop", {}) in the middle, a { "ring", r = ..., high = 60 } in w:land, a sea (sea = 1200), or under = "cliff" for a floating world.')
	end
end)

check("copies", "Copies differ from each other.", function(w: any, _: any, _: any, add: any)
	local groups: { [string]: { any } } = {}
	for _, item in w.items do
		if not item.line and not item.air and item.folder ~= "Marks" and item.folder ~= "Buildings" then
			local key = `{item.id}|{floor(item.scale * 50 + 0.5)}|{floor((item.turn % 360) / 4)}`
			groups[key] = groups[key] or {}
			table.insert(groups[key], item)
		end
	end
	for _, list in groups do
		if #list > 3 then
			-- how many of them stand within 60 studs of the first?
			for _, one in list do
				local near = 0
				for _, other in list do
					if (one.x - other.x) ^ 2 + (one.z - other.z) ^ 2 < 60 * 60 then
						near += 1
					end
				end
				if near > 4 then
					add("look", `{near} times the same {name(one)} with the same size and turn stands around {at(one.x, one.z)}.`, { one.x, one.y, one.z }, "Leave scale and turn away, then every copy differs; or make one in five another piece.")
					break
				end
			end
		end
	end
end)

check("straight lines", "Small things are turned a little.", function(w: any, _: any, _: any, add: any)
	local all, straight = 0, 0
	for _, item in w.items do
		if item.folder == "Props" and not item.line and not item.air then
			all += 1
			local off = abs((item.turn + 45) % 90 - 45)
			if off < 0.5 then
				straight += 1
			end
		end
	end
	if all >= 12 and straight / all > 0.75 and w.style.id ~= "orbit" then
		add("look", string.format("%d of %d small things stand exactly at 0 or 90 degrees; that looks machine-made.", straight, all), nil, "Leave turn away, or use face = { x, z }.")
	end
end)

check("colours", "The colours belong to the style.", function(w: any, facts: any, _: any, add: any)
	local palette = {}
	for _, look in w.style.looks do
		for _, hex in look.colors do
			local c = roblox.Color3.fromHex(hex)
			table.insert(palette, { c.R, c.G, c.B })
		end
	end
	local total, strong, neon, stray = 0, 0, 0, 0
	local who: { [string]: number } = {}
	local cache = {}
	for _, f in facts do
		if f.seen and f.folder ~= "Marks" and f.r < 200 then
			-- about the half of a box that one sees
			local area = (f.sx * f.sy + f.sy * f.sz + f.sx * f.sz) * 4 * (1 - f.clear)
			if f.folder ~= "Ground" and f.folder ~= "Paths" then
				total += area
				local r, g, b = f.color.R, f.color.G, f.color.B
				if f.material == "Neon" then
					neon += area
				end
				local hi, lo = max(r, g, b), min(r, g, b)
				if hi > 0.55 and (hi - lo) / hi > 0.72 then
					strong += area
				end
				local key = floor(r * 40) * 1600 + floor(g * 40) * 40 + floor(b * 40)
				local far = cache[key]
				if not far then
					far = huge
					for _, p in palette do
						-- shades of one colour are fine: compare the hue part more strictly than the brightness
						local k = (r * p[1] + g * p[2] + b * p[3]) / max(1e-6, p[1] * p[1] + p[2] * p[2] + p[3] * p[3])
						local off = (r - p[1] * k) ^ 2 + (g - p[2] * k) ^ 2 + (b - p[3] * k) ^ 2 + (0.18 * (k - 1)) ^ 2
						far = min(far, off)
					end
					cache[key] = far
				end
				if far > 0.012 then
					stray += area
					local label = (if f.item then name(f.item) else f.name) .. " (" .. f.color:ToHex() .. ")"
					who[label] = (who[label] or 0) + area
				end
			end
		end
	end
	if total == 0 then
		return
	end
	local id = w.style.id
	if stray / total > LIMIT.stray then
		local worst, size = "", 0
		for label, area in who do
			if area > size then
				worst, size = label, area
			end
		end
		add("look", string.format("%.0f percent of the surface has colours that are not in the style, most of it: %s.", stray / total * 100, worst), nil, 'Use the names of the style ("wall", "accent" ...) instead of colours by hand.')
	end
	local neonLimit = LIMIT.neonStyle[id] or LIMIT.neon
	if neon / total > neonLimit then
		add(if neon / total > neonLimit * 2 then "bad" else "look", string.format("Neon covers %.1f percent of the surface; this style carries %.0f.", neon / total * 100, neonLimit * 100), nil, "Only lamps, danger and goals should glow.")
	end
	local strongLimit = LIMIT.strongStyle[id] or LIMIT.strong
	if strong / total > strongLimit then
		add("look", string.format("Very strong colours cover %.0f percent of the surface; keep them for things that players touch (up to %.0f here).", strong / total * 100, strongLimit * 100), nil, "Take softer walls or fewer accent pieces.")
	end
end)

check("budget", "Parts and lamps stay inside what phones can carry.", function(w: any, facts: any, cells: any, add: any)
	if #facts > LIMIT.parts then
		add(if #facts > LIMIT.partsMax then "bad" else "look", `The world has {#facts} parts; plan with {LIMIT.parts}.`, nil, "Use inside = false for houses nobody enters, simple = true for far trees.")
	end
	local worst, wx, wz = 0, 0, 0
	for key, _ in cells do
		local i, k = string.match(key, "^(%-?%d+):(%-?%d+)$")
		local gi, gk = tonumber(i) :: number, tonumber(k) :: number
		if gi % 3 == 0 and gk % 3 == 0 then
			local sum = 0
			for a = gi - 5, gi + 5 do
				for b = gk - 5, gk + 5 do
					sum += #(cells[a .. ":" .. b] or {})
				end
			end
			if sum > worst then
				worst, wx, wz = sum, gi * CELL, gk * CELL
			end
		end
	end
	if worst > LIMIT.near * 1.6 then
		add("look", `About {floor(worst / 1.6)} parts stand within 90 studs of {at(wx, wz)}.`, { wx, 0, wz }, "Spread them, or use simpler pieces there.")
	end
	local lights, shadows = 0, 0
	for _, item in w.root:GetDescendants() do
		if item:IsA("Light") then
			lights += 1
			if item.Shadows then
				shadows += 1
			end
		end
	end
	if lights > LIMIT.lights then
		add("look", `The world has {lights} lights; phones become slow above {LIMIT.lights}.`, nil, "off = true builds a lamp without its light.")
	end
	if shadows > LIMIT.shadows then
		add("look", `{shadows} lights throw shadows; {LIMIT.shadows} are enough.`, nil, "Leave shadows away except for one or two large fires.")
	end
end)

check("movement", "Something moves without the player.", function(w: any, _: any, _: any, add: any)
	local moving = if w.ground and w.ground.water then 1 else 0
	for _, item in w.root:GetDescendants() do
		if item:IsA("ParticleEmitter") or item:IsA("Smoke") or item:IsA("Fire") or item:IsA("Beam") then
			moving += 1
		elseif item:HasTag("Spin") or item:HasTag("Mover") or item:HasTag("Coin") then
			moving += 1
		end
	end
	if w.light and w.light.Clouds and not (w.light.inside == true) then
		moving += 1
	end
	if moving < 3 then
		add("look", "Almost nothing moves in this world.", nil, 'Add smoke, mist, fireflies, a windmill or something with the tag Spin: w:put("fireflies", { x = ..., z = ... }).')
	end
end)

check("views", "There are cameras for the pictures.", function(w: any, _: any, _: any, add: any)
	if #w.views == 0 then
		add("look", "There is no view: `rbx look` does not know where to stand.", nil, 'w:view(1, "What a new player sees first", { x, y, z }, { x, y, z })')
	end
end)

-- ----------------------------------------------------------------------------------------------- for people who write pieces

-- Do two turned boxes touch? Boxes are grown by `grow` first (separating axes).
local function touch(a: Fact, b: Fact, grow: number): boolean
	if abs(a.x - b.x) > a.ex + b.ex + grow or abs(a.y - b.y) > a.ey + b.ey + grow or abs(a.z - b.z) > a.ez + b.ez + grow then
		return false
	end
	local ax, bx = { a.cf.RightVector, a.cf.UpVector, a.cf.LookVector }, { b.cf.RightVector, b.cf.UpVector, b.cf.LookVector }
	local ha, hb = { a.sx, a.sy, a.sz }, { b.sx, b.sy, b.sz }
	local d = Vector3.new(b.x - a.x, b.y - a.y, b.z - a.z)
	local function apart(n: any): boolean
		local l = n.Magnitude
		if l < 1e-4 then
			return false
		end
		local reach = grow * l
		for i = 1, 3 do
			reach += abs(ax[i]:Dot(n)) * ha[i] + abs(bx[i]:Dot(n)) * hb[i]
		end
		return abs(d:Dot(n)) > reach
	end
	for i = 1, 3 do
		if apart(ax[i]) or apart(bx[i]) then
			return false
		end
	end
	for i = 1, 3 do
		for k = 1, 3 do
			if apart(ax[i]:Cross(bx[k])) then
				return false
			end
		end
	end
	return true
end

-- Parts of one piece that touch nothing which leads to the ground: boards that hang in the air by mistake.
-- Gives a list of { part names }. `foot` = height up to which a part counts as standing.
function Check.loose(w: any, item: any, foot: number?): { string }
	local list: { Fact } = {}
	for _, f in collect(w) do
		if f.item == item and f.seen then
			table.insert(list, f)
		end
	end
	local group = {}
	for i = 1, #list do
		group[i] = i
	end
	local function root(i: number): number
		while group[i] ~= i do
			group[i] = group[group[i]]
			i = group[i]
		end
		return i
	end
	for i = 1, #list do
		for k = i + 1, #list do
			if root(i) ~= root(k) and touch(list[i], list[k], 0.06) then
				group[root(i)] = root(k)
			end
		end
	end
	local size: { [number]: number }, stands: { [number]: boolean } = {}, {}
	for i, f in list do
		local r = root(i)
		size[r] = (size[r] or 0) + 1
		if f.y - f.ey < (foot or 0.35) + item.y then
			stands[r] = true
		end
	end
	-- a thing that hangs from a wall or floats has no foot: then its largest group is the body
	local any = next(stands) ~= nil
	local best, most = nil, 0
	for r, n in size do
		if n > most then
			best, most = r, n
		end
	end
	local names, seen = {}, {}
	for i, f in list do
		local r = root(i)
		if not (if any then stands[r] else r == best) and not seen[r .. f.name] then
			seen[r .. f.name] = true
			table.insert(names, string.format("%s at %.1f, %.1f, %.1f", f.name, f.x - item.x, f.y - item.y, f.z - item.z))
		end
	end
	return names
end

-- ----------------------------------------------------------------------------------------------- run

-- only: { "floats", "edge" } runs a few; most rows per check: 8
function Check.run(w: any, options: any?): { Row }
	local o = options or {}
	local facts = collect(w)
	local cells = grid(facts)
	local rows: { Row } = {}
	for _, one in CHECKS do
		local id, good, run = one[1], one[2], one[3]
		if not o.only or table.find(o.only, id) then
			local count, more = 0, 0
			local function add(state: string, say: string, place: { number }?, what: string?)
				if count >= (o.most or 8) then
					more += 1
					return
				end
				count += 1
				table.insert(rows, { name = id, state = state, say = say, place = place, ["do"] = what })
			end
			run(w, facts, cells, add)
			if more > 0 then
				table.insert(rows, { name = id, state = "look", say = `And {more} more of the same kind ({id}).` })
			elseif count == 0 then
				table.insert(rows, { name = id, state = "ok", say = good })
			end
		end
	end
	return rows
end

Check.inside = inside
Check.blocked = blocked


return Check

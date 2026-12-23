--!strict
-- @part world/plans/frame | what all plans share: own coordinates, a fitting ground, the first view, the horizon | needs world/base
--
-- A plan is drawn once around its own middle, +z towards the visitor, and can then stand anywhere, turned as one likes.
-- When the world is still empty, the plan also makes the ground, the start, the cameras and the horizon, so that
-- World.new, w:compose("village"), w:save() are already a whole place. What is there already is never made twice.
--
--   local f = Frame.new(w, o, 120)          -- 120 studs around the middle belong to this plan
--   f:base({ shapes = { ... } })            -- only when nothing is there
--   f:put("house", 30, -20, { face = { 0, 0 } })
--   f:finish({ spawn = { 0, 90 }, goal = { 0, 20, -30 } })

local Shape = require("../base/shape")

local Frame = {}
Frame.__index = Frame

export type Frame = any

local rad, sin, cos, max, min = math.rad, math.sin, math.cos, math.max, math.min

function Frame.new(w: any, o: any, r: number): Frame
	local a = rad(o.turn or 0)
	return setmetatable({
		w = w, o = o, x = o.x or 0, z = o.z or 0, turn = o.turn or 0, r = r, c = cos(a), s = sin(a), style = w.style.id,
		alone = w.ground == nil and #w.decks == 0, random = w.row:fork("plan", o.x or 0, o.z or 0, r),
	}, Frame) :: any
end

-- plan -> world
function Frame.at(self: Frame, x: number, z: number): (number, number)
	return self.x + x * self.c + z * self.s, self.z - x * self.s + z * self.c
end

local function moved(self: Frame, p: any): any
	if #p == 3 then
		local x, z = self:at(p[1], p[3])
		return { x, p[2], z }
	end
	local x, z = self:at(p[1], p[2])
	return { x, z }
end

function Frame.points(self: Frame, list: { any }): { any }
	local out = {}
	for i, p in list do
		out[i] = moved(self, p)
	end
	return out
end

function Frame.height(self: Frame, x: number, z: number): number
	local wx, wz = self:at(x, z)
	return self.w:height(wx, wz) or 0
end

-- Like w:put, with the numbers of the plan.
function Frame.put(self: Frame, id: string, x: number, z: number, o: any?): any
	local opts = if o then table.clone(o) else {}
	opts.x, opts.z = self:at(x, z)
	if opts.face then
		opts.face = moved(self, opts.face)
	elseif opts.turn then
		opts.turn += self.turn
	else
		opts.base = self.turn
	end
	for _, name in { "from", "to" } do
		if opts[name] and type(opts[name][1]) == "number" then
			opts[name] = moved(self, opts[name])
		end
	end
	if opts.points then
		opts.points = self:points(opts.points)
	end
	return self.w:put(id, opts)
end

-- A line piece through points of the plan: fence, hedge, castle-wall ...
function Frame.line(self: Frame, id: string, points: { any }, o: any?): any
	local opts = if o then table.clone(o) else {}
	opts.points = self:points(points)
	return self.w:put(id, opts)
end

-- Something that hangs between two places, `up` studs over the ground there: string-lights, bunting, cables
function Frame.hang(self: Frame, id: string, a: { number }, b: { number }, o: any?): any
	local opts = if o then table.clone(o) else {}
	opts.from = moved(self, { a[1], self:height(a[1], a[3]) + a[2], a[3] })
	opts.to = moved(self, { b[1], self:height(b[1], b[3]) + b[2], b[3] })
	return self.w:put(id, opts)
end

function Frame.path(self: Frame, points: { any }, o: any?)
	self.w:path(self:points(points), o)
end

function Frame.sight(self: Frame, a: { number }, b: { number }, wide: number?)
	self.w:sight(moved(self, a), moved(self, b), wide)
end

-- Keeps the first view free: nothing tall within 23 studs of the start and of the first part of the way, and a lane to the goal.
function Frame.open(self: Frame, start: { number }, goal: { number })
	local dx, dz = goal[1] - start[1], goal[2] - start[2]
	local long = math.max(1, math.sqrt(dx * dx + dz * dz))
	dx, dz = dx / long, dz / long
	self:sight({ start[1] - dx * 22, start[2] - dz * 22 }, { start[1] + dx * 34, start[2] + dz * 34 }, 46)
	self:sight(start, goal, 30)
end

function Frame.scatter(self: Frame, ids: any, o: any): number
	local opts = table.clone(o)
	opts.x, opts.z = self:at(o.x or 0, o.z or 0)
	if o.within ~= nil then
		local test: any = o.within
		opts.within = function(wx: number, wz: number): boolean
			local dx, dz = wx - self.x, wz - self.z
			return test(dx * self.c - dz * self.s, dx * self.s + dz * self.c)
		end
	end
	return self.w:scatter(ids, opts)
end

-- Levels the terrain; on plates nothing happens. Gives the height.
function Frame.level(self: Frame, x: number, z: number, wide: number, deep: number, soft: number?): number
	local wx, wz = self:at(x, z)
	return self.w:level({ x = wx, z = wz, w = wide, d = deep, turn = self.turn, soft = soft or 18 })
end

-- A round paved place: a disc of stone with a border that lies a hand over the ground.
function Frame.paved(self: Frame, x: number, z: number, r: number, looks: { string }?, o: any?)
	local y = self:level(x, z, r * 2, r * 2, 14)
	local wx, wz = self:at(x, z)
	if self.w.style.path.kind == "paving" then
		self.w:pave({ x = wx, z = wz, r = r })
		return
	end
	local spec = if o then table.clone(o) else {}
	spec.x, spec.z, spec.y = wx, wz, y + (spec.up or 0.34)
	spec.round, spec.size, spec.thick = true, { r * 2, r * 2 }, spec.thick or 2
	spec.pattern, spec.looks = spec.pattern or "rings", looks or spec.looks or { "path", "curb" }
	spec.name = spec.name or "Square"
	self.w:plate(spec)
end

-- Is this world one of soft terrain (island, hearth, lantern) or one of plates (sunny, neon, orbit)?
function Frame.soft(self: Frame): boolean
	local kind = self.w.style.path.kind
	return self.w.ground ~= nil or kind == "ground" or kind == "paving"
end

-- The ground for a plan that starts in an empty world.
-- shapes: more shapes of terrain, laid over soft hills. sea = true: this plan needs water. hills = height of soft waves.
function Frame.base(self: Frame, o: any?)
	if not self.alone then
		return
	end
	local spec = o or {}
	local w, r = self.w, spec.r or self.r
	if spec.holes then -- the plan lays its own ground between houses that close it on all sides
		self.far = { { id = "far-skyline", r = r + 90 } }
		return
	end
	local id = self.style
	local soft = self:soft()
	if soft or spec.sea then
		local shapes: { any } = { { "hills", high = spec.hills or 2.4, wide = 62 } }
		if spec.ring then -- hills around the place, before its own shapes: a castle hill keeps its height
			table.insert(shapes, { "ring", x = self.x, z = self.z, r = spec.ring, high = 40, wide = 70, gap = spec.gap })
		end
		for _, shape in spec.shapes or {} do
			local own = table.clone(shape)
			if own.x or own.z then
				own.x, own.z = self:at(own.x or 0, own.z or 0)
			end
			if own.points then
				own.points = self:points(own.points)
			end
			table.insert(shapes, own)
		end
		if id == "island" or spec.sea then
			if not spec.coast then
				table.insert(shapes, { "island", x = self.x, z = self.z, r = r + 34, shore = 34, deep = 16 })
			end
			local side = 2 * (r + 90)
			w:land({ size = { side, side }, water = 0, base = spec.level or 7, sea = r + 620, height = spec.height, shapes = shapes })
			self.far = { { id = "far-islands", r = r + 330 } }
		else
			local dark = id == "lantern"
			if not spec.ring then
				table.insert(shapes, { "ring", x = self.x, z = self.z, r = r + (if dark then 26 else 46), high = if dark then 24 else 40, wide = if dark then 50 else 70, gap = spec.gap })
			end
			local side = 2 * (r + (if dark then 84 else 110))
			w:land({ size = { side, side }, base = spec.level or 8, water = spec.water, facets = w.style.path.kind == "paving" and not spec.water, wood = { x = self.x, z = self.z, r = spec.wood or r - 12 }, height = spec.height, shapes = shapes })
			self.far = if dark then { { id = "far-woods", r = r + 30 } }
				elseif w.style.path.kind == "paving" then { { id = "forest", r = spec.forest or r - 4, deep = side / 2 - (spec.forest or r - 4) - 6, y = 0 }, { id = "far-peaks", r = r + 300 }, { id = "clouds", r = 440, high = 150 } }
				else { { id = "far-woods", r = r + 34, high = 40, rows = 2 }, { id = "far-peaks", r = r + 300 } }
		end
	else
		local side = 2 * (r + (if id == "sunny" then 6 else 20))
		if id == "sunny" then
			side = 2 * (r + 74) -- a closed bowl: the lawn runs under the cliffs around it
			w:plate({ x = self.x, z = self.z, turn = self.turn, size = { side, side }, pattern = "checks", tile = 16 })
			self.far = { { id = "bowl", r = r + 12, y = 0 }, { id = "clouds", r = 420, high = 190 } }
		elseif id == "neon" then
			w:plate({ x = self.x, z = self.z, turn = self.turn, size = { side, side }, pattern = "tiles", tile = 14 })
			self.far = { { id = "far-skyline", r = r + 90 } }
		else
			w:plate({ x = self.x, z = self.z, turn = self.turn, size = { side, side }, pattern = "tiles", tile = 14, under = spec.under, rim = { look = "trim", high = 1.4, wide = 2.4 } })
			self.far = { { id = "ring-wall", r = r + 8, y = 0 }, { id = "planet", angle = 196 + self.turn } }
			if not w.light then
				w:mood("orbit-night") -- a deck under the stars, not under a blue sky
			end
		end
	end
end

-- Start, cameras, horizon. spawn = { x, z }, goal = { x, z } or { x, y, z } (y over the ground there),
-- views = { { "text", x, z, goal, back }, ... } from eye height, above = { eye, goal } for one picture from above
function Frame.finish(self: Frame, spec: any): any
	local w, o = self.w, self.o
	local first = w.start == nil and o.spawn ~= false and spec.spawn ~= nil
	local function goal(p: any): any
		if #p == 3 then
			local x, z = self:at(p[1], p[3])
			return { x, self:height(p[1], p[3]) + p[2], z }
		end
		return moved(self, p)
	end
	if first then
		local x, z = self:at(spec.spawn[1], spec.spawn[2])
		local look = goal(spec.goal)
		-- a player starts a little turned away from the goal: it stands at a third of the picture and not behind his own head
		local a = rad(spec.aside or 0)
		local dx, dz = look[1] - x, look[#look] - z
		w:spawn({ x = x, z = z, face = { x + dx * cos(a) + dz * sin(a), z + dz * cos(a) - dx * sin(a) }, y = spec.y })
		w:eyes(1, spec.text or "What a new player sees first", x, z, look, spec.back)
	end
	if o.views ~= false then
		for _, view in spec.views or {} do
			local x, z = self:at(view[2], view[3])
			w:eyes(#w.views + 1, view[1], x, z, goal(view[4]), view[5])
		end
		if spec.above and first then
			local a, b = spec.above[1], spec.above[2]
			local ax, az = self:at(a[1], a[3])
			local bx, bz = self:at(b[1], b[3])
			w:view(#w.views + 1, "From above", { ax, a[2] + self:height(0, 0), az }, { bx, b[2] + self:height(0, 0), bz })
		end
	end
	if self.far and o.backdrop ~= false then
		for _, one in self.far do
			local far = table.clone(one)
			local id = far.id
			far.id = nil
			far.x, far.z = self.x, self.z
			far.y = far.y or (if w.ground and w.ground.water then w.ground.water elseif w.ground then w.ground.base - 6 else -8)
			w:put(id, far)
		end
	end
	return { x = self.x, z = self.z, r = self.r, turn = self.turn }
end

-- A ring of things that look to the middle: draw(x, z, angle in degrees, number). 0 degrees is +z, the side of the visitor.
function Frame.ring(self: Frame, r: number, angles: { number }, draw: (number, number, number, number) -> ())
	for i, a in angles do
		draw(sin(rad(a)) * r, cos(rad(a)) * r, a, i)
	end
end

-- A closed way around the middle.
function Frame.loop(r: number, n: number, wild: number?, random: any?): { { number } }
	local out = {}
	for i = 0, n do
		local a = i * 2 * math.pi / n
		local far = r + (if wild and random and i < n then random:number(-wild, wild) else 0)
		out[i + 1] = { sin(a) * far, cos(a) * far }
	end
	out[n + 1] = { out[1][1], out[1][2] }
	return out
end

Frame.shape = Shape
Frame.way = Shape.way
Frame.curve = Shape.curve
Frame.min, Frame.max = min, max
return Frame

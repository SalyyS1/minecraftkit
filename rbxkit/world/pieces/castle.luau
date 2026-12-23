--!strict
-- @part world/pieces/castle | walls, gates, towers, a keep, ruins, stairs, fences, a windmill, a clock tower, statues | needs world/pen, world/pieces/shared
--
-- Line pieces (fence, castle-wall, stone-wall, palisade, block-wall) take points = { {x, z}, {x, z}, ... } or to = { x, z }
-- and follow the ground. Towers and gates stand alone; let walls end inside of them.

local Shape = require("../base/shape")
local Shared = require("./shared")
local Lamps = require("./lamps")
local People = require("./people")

local Castle: { [string]: any } = {}
local window, door, roof, rail = Shared.window, Shared.door, Shared.roof, Shared.rail

-- Calls draw(pen at the middle of a run of about `every` studs, its length, number) along the points of a line piece.
local function along(pen: any, o: any, w: any, every: number, draw: (any, number, number, number, boolean) -> ())
	local points = o.points or { o.from or { o.x or 0, o.z or 0 }, o.to or { (o.x or 0) + 20, o.z or 0 } }
	local count = 0
	for i = 1, #points - 1 do
		local a, b = points[i], points[i + 1]
		local dx, dz = b[1] - a[1], b[2] - a[2]
		local long = math.sqrt(dx * dx + dz * dz)
		local n = math.max(1, math.floor(long / every + 0.5))
		for k = 1, n do
			local t0, t1 = (k - 1) / n, k / n
			local x0, z0, x1, z1 = a[1] + dx * t0, a[2] + dz * t0, a[1] + dx * t1, a[2] + dz * t1
			local y0, y1 = o.y or w:height(x0, z0) or 0, o.y or w:height(x1, z1) or 0
			count += 1
			-- the pen looks along +x from the start to the end of the run
			draw(pen:at((x0 + x1) / 2, math.min(y0, y1), (z0 + z1) / 2, math.deg(math.atan2(-dz, dx))), long / n, count, y1 - y0, i == #points - 1 and k == n)
		end
	end
	return count
end

-- ----------------------------------------------------------------------------------------------- fences

local FENCE: { [string]: (any, number, number, number) -> () } = {
	rail = function(p: any, long: any, _: any, up: any)
		local random = p.random
		p:box(1.1, 3.8, 1.1, -long / 2, -0.5, 0, "wood", { ry = random:number(-12, 12), name = "Post" })
		for _, y in { 1.2, 2.6 } do
			p:beam({ -long / 2, y + math.max(0, -up), 0.1 }, { long / 2, y + math.max(0, up), 0.1 }, 0.75, 0.6, "plank~", { wob = 0.8, more = 0.3, name = "Rail" })
		end
	end,
	picket = function(p: any, long: any, _: any, up: any)
		for _, y in { 0.9, 2.4 } do
			p:beam({ -long / 2, y + math.max(0, -up), 0 }, { long / 2, y + math.max(0, up), 0 }, 0.6, 0.4, "white", { name = "Rail" })
		end
		local n = math.max(2, math.floor(long / 2))
		for i = 0, n - 1 do
			local x = -long / 2 + (i + 0.5) * long / n
			local y = math.max(0, -up) + up * (i + 0.5) / n + (if up < 0 then -up else 0) * 0
			p:box(1, 3.4, 0.35, x, y, 0.3, "white", { name = "Board" })
			p:bar(0.72, 0.72, 0.34, x, y + 3.4, 0.3, "white", { rz = 45, name = "Board", pass = true })
		end
	end,
	crooked = function(p: any, long: any, i: any, up: any)
		local random = p.random
		p:box(1, random:number(3.4, 4.6), 1, -long / 2, -0.5, 0, "wood", { rz = random:number(-7, 7), rx = random:number(-5, 5), name = "Post" })
		for k, y in { 1.1, 2.3 } do
			if not ((i + k) % 6 == 0) then
				p:beam({ -long / 2, y + math.max(0, -up) + random:number(-0.3, 0.3), 0.1 }, { long / 2, y + math.max(0, up) + random:number(-0.3, 0.3), 0.1 }, 0.65, 0.6, "wood~", { name = "Rail" })
			else
				p:beam({ -long / 2, y, 0.2 }, { long * 0.2, 0.1, 0.9 }, 0.65, 0.6, "wood~", { name = "Rail", pass = true })
			end
		end
	end,
	metal = function(p: any, long: any, _: any, _up: any)
		p:box(0.7, 4, 0.7, -long / 2, 0, 0, "dark", { name = "Post" })
		for _, y in { 0.4, 3.6 } do
			p:box(long, 0.4, 0.4, 0, y, 0, "dark", { name = "Rail" })
		end
		local n = math.max(3, math.floor(long / 1.5))
		for i = 1, n - 1 do
			p:box(0.14, 3.2, 0.14, -long / 2 + i * long / n, 0.5, 0, "dark", { pass = true })
		end
	end,
	guard = function(p: any, long: any, _: any, _up: any)
		p:box(1, 3.6, 1, -long / 2, 0, 0, "trim", { name = "Post" })
		p:box(long, 0.45, 0.7, 0, 3.4, 0, "accent", { name = "Rail" })
		p:box(long - 0.5, 2.4, 0.2, 0, 0.6, 0, "glass", { name = "Pane" })
	end,
}

Castle.fence = {
	say = "A fence along points: rail, picket, crooked, metal or guard (glass).", size = { 20, 4, 1 }, line = true, folder = "Props", stem = nil,
	options = { kind = "rail, picket, crooked, metal or guard", every = "studs between posts (7)", close = "false: no last post" },
	make = function(pen: any, o: any, w: any)
		local kind = o.kind or "rail"
		local draw = FENCE[kind]
		if not draw then
			error(`There is no fence "{kind}". There are: rail, picket, crooked, metal, guard`, 0)
		end
		along(pen, o, w, o.every or (if kind == "crooked" then 6 elseif kind == "guard" then 8 else 7), draw)
		if o.close ~= false and kind ~= "picket" then
			local points = o.points or { { 0, 0 }, o.to or { (o.x or 0) + 20, o.z or 0 } }
			local last = points[#points]
			local look = if kind == "metal" then "dark" elseif kind == "guard" then "trim" else "wood"
			pen:box(1, 3.9, 1, last[1], (o.y or w:height(last[1], last[2]) or 0) - 0.4, last[2], look, { name = "Post" })
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- walls

Castle["castle-wall"] = {
	say = "A stone wall with a walk on top, battlements and pillars, along points.", size = { 40, 16, 5 }, line = true, folder = "Buildings",
	options = { high = "height (13)", thick = "thickness (4)", teeth = "false: no battlements" },
	make = function(pen: any, o: any, w: any)
		local high, thick = o.high or 13, o.thick or 4
		local random = pen.random
		along(pen, o, w, 14, function(p: any, long: any, i: any, up: any, last: any)
			local foot = -5 - math.abs(up) -- the ground may sink between two pillars
			p:box(long + 0.1, high - foot, thick + (i % 2) * 0.08, 0, foot, 0, "stone")
			p:box(long + 0.1, 2.4 - foot + (i % 2) * 0.06, thick + 1 + (i % 2) * 0.08, 0, foot - 0.08, 0, "stone-")
			p:box(long + 0.24, 0.9, thick + 1.2, 0, high - 0.4 + (i % 2) * 0.05, 0, "stone+")
			p:box(2.2, high - foot + 0.86 + (i % 2) * 0.1, thick + 1.8, -long / 2, foot - 0.16, 0, "stone-", { name = "Pillar" })
			if last then
				p:box(2.2, high - foot + 0.7, thick + 1.8, long / 2, foot, 0, "stone-", { name = "Pillar" })
			end
			if o.teeth ~= false then
				for k = 0, 2 do
					local x = -long / 2 + (k + 0.5) * long / 3 + 0.6
					p:box(long / 3 - 2, 2.2, 1, x, high + 0.5, thick / 2 + 0.05, "stone")
					p:box(long / 3 - 1.7, 0.4, 1.3, x, high + 2.7, thick / 2 + 0.05, "stone+", { pass = true })
				end
			end
			for _ = 1, 3 do
				local side = if random:chance(0.5) then 1 else -1
				p:box(random:number(1.5, 3), random:number(0.8, 1.3), 0.4, random:number(-long / 2 + 2, long / 2 - 2), random:number(2.8, high - 2.4), side * (thick / 2 + random:number(-0.04, 0.14)), "stone~", { pass = true, name = "Stone" })
			end
			if i % 3 == 2 then
				p:box(0.8, 3, 0.76, 0, high * 0.45, thick / 2, "dark", { pass = true })
			end
		end)
	end,
}

Castle["stone-wall"] = {
	say = "A low wall of field stones along points, a knee to a hip high.", size = { 20, 3.4, 2 }, line = true, folder = "Props",
	options = { high = "height (3)" },
	make = function(pen: any, o: any, w: any)
		local high = o.high or 3
		local random = pen.random
		along(pen, o, w, 4.4, function(p: any, long: any, _: any, up: any)
			local lift = math.max(0, up) / 2
			p:box(long + 0.1, high * 0.62 + 1, 1.7, 0, -1 + lift, 0, "stone~", { wob = 0.6 })
			p:box(long * 0.56, high * 0.42, 1.8, -long * 0.22, high * 0.55 + lift, 0, "stone~", { wob = 1.6 })
			p:box(long * 0.46, high * 0.36, 1.7, long * 0.26, high * 0.56 + lift, 0, "stone~", { wob = 1.6 })
			if random:chance(0.4) then
				p:box(1.2, 0.4, 1.2, random:number(-1, 1), high * 0.9 + lift, 0, "moss", { pass = true, name = "Moss" })
			end
		end)
	end,
}

Castle["dry-wall"] = {
	say = "A wall of piled field stones through points; its top runs in one calm line over the bumps of the ground.", size = { 30, 3.4, 2 }, line = true, folder = "Props",
	options = { high = "height (3)", look = "look of the stones (curb)" },
	make = function(pen: any, o: any, w: any)
		local random = pen.random
		local points = o.points or { o.from or { o.x or 0, o.z or 0 }, o.to or { (o.x or 0) + 30, o.z or 0 } }
		local way = Shape.way(points)
		local high = o.high or 3
		local n = math.max(1, math.floor(way.long / 9 + 0.5))
		local step = way.long / n
		local y = {}
		for i = 0, n do
			local x, z = way:at(i * step)
			y[i] = o.y or w:height(x, z) or 0
		end
		local top = {}
		for i = 0, n do -- one bump more or less does not show
			top[i] = (y[math.max(0, i - 1)] + 2 * y[i] + y[math.min(n, i + 1)]) / 4
		end
		for i = 1, n do
			local x0, z0 = way:at((i - 1) * step)
			local x1, z1 = way:at(i * step)
			local a, b = top[i - 1], top[i]
			local low = 0 -- the foot goes down to the lowest place under this run
			for k = 0, 4 do
				local x, z = x0 + (x1 - x0) * k / 4, z0 + (z1 - z0) * k / 4
				low = math.max(low, a + (b - a) * k / 4 - (o.y or w:height(x, z) or 0))
			end
			local tall = high + low + 0.4
			local flip = i % 2 == 0
			local long = math.sqrt((x1 - x0) ^ 2 + (z1 - z0) ^ 2)
			pen:at((x0 + x1) / 2, (a + b) / 2, (z0 + z1) / 2, math.deg(math.atan2(-(z1 - z0), x1 - x0)) + (if flip then 180 else 0), 0, math.deg(math.atan2(if flip then a - b else b - a, long)))
				:form("dry-wall", long * 1.1, tall, 1.9, 0, high - tall / 2, 0, (o.look or "curb") .. "~", { ry = random:number(-1.2, 1.2), name = "Wall" })
		end
	end,
}

Castle.palisade = {
	say = "Pointed logs side by side along points.", size = { 20, 11, 1.4 }, line = true, folder = "Buildings", options = { high = "height (9)" },
	make = function(pen: any, o: any, w: any)
		local high = o.high or 9
		local random = pen.random
		along(pen, o, w, 1.7, function(p: any, _: any, i: any)
			local h = high * random:number(0.92, 1.08)
			p:pole(h + 1, 1.75, 0, -1, 0, "trunk~", { rz = random:number(-1.4, 1.4), name = "Log" })
			p:pyramid(1.35, 1.3, 1.35, 0, h - 0.05, 0, "plank~", { pass = true, name = "Tip" })
			if i % 6 == 0 then
				p:box(10.4, 0.6, 0.4, -4, high * 0.72, -0.85, "wood", { pass = true })
			end
		end)
	end,
}

Castle["block-wall"] = {
	say = "A clean wall of large blocks with a cap, along points.", size = { 20, 8, 2 }, line = true, folder = "Buildings",
	options = { high = "height (7)", look = "look of the blocks (base)", cap = "look of the cap (trim)", studs = "true: toy studs on top" },
	make = function(pen: any, o: any, w: any)
		local high, look, cap = o.high or 7, o.look or "base", o.cap or "trim"
		local studs = o.studs or (o.studs == nil and w.style.shapes.studs)
		along(pen, o, w, 12, function(p: any, long: any, _: any, _: any, last: any)
			p:box(long, high + 0.5, 2, 0, -0.5, 0, look)
			p:box(long, 0.9, 2.6, 0, high, 0, cap)
			p:box(long, 1, 2.4, 0, -0.4, 0, look .. "-", { name = "Foot" })
			p:box(1.4, high + 0.5, 2.5, -long / 2, -0.5, 0, look .. "+", { name = "Pillar" })
			if last then
				p:box(1.4, high + 0.5, 2.5, long / 2, -0.5, 0, look .. "+", { name = "Pillar" })
			end
			if studs then
				for i = 0, 2 do
					p:pole(0.45, 1.4, -long / 3 + i * long / 3, high + 0.9, 0, cap, { pass = true })
				end
			end
		end)
	end,
}

-- ----------------------------------------------------------------------------------------------- towers, gate, keep

-- A round-looking tower body of eight corners: two boxes turned by 45 degrees.
local function octagon(pen: any, wide: number, high: number, y: number, look: string, extra: any?)
	local s = wide * 0.924 * 0.77
	local e = extra or {}
	for i = 0, 3 do
		local one = table.clone(e)
		one.ry = i * 45
		pen:box(wide * 0.98, high, wide * 0.406, 0, y, 0, look, one)
	end
	return s
end

local function teeth(pen: any, wide: number, y: number, n: number, look: string)
	for i = 0, n - 1 do
		pen:at(0, y, 0, i * 360 / n):box(math.pi * wide / n * 0.55, 2.2, 1, 0, 0, wide / 2 - 0.5, look)
	end
end

Castle.tower = {
	say = "An eight-sided stone tower with a pointed roof or battlements, slits and a door.", size = { 17, 46, 17 }, folder = "Buildings", flat = 8,
	options = { high = "height of the stone (26)", wide = "width (13)", top = "roof, teeth or none (roof)", flag = "true: a flag on top", door = "false: no door", roof = "look of the roof" },
	make = function(pen: any, o: any)
		local high, wide = o.high or 26, o.wide or 13
		octagon(pen, wide + 1.8, 4, -1, "stone-")
		octagon(pen, wide, high, 0, "stone")
		octagon(pen, wide + 0.9, 0.9, high * 0.52, "stone+")
		octagon(pen, wide + 2.4, 1.2, high - 0.4, "stone+")
		octagon(pen, wide + 2.2, 4.6, high + 0.8, "stone")
		for i = 1, 8 do
			pen:at(0, 0, 0, i * 45):box(0.9, 1.6, 1.4, 0, high - 1.9, wide / 2 + 0.1, "stone-", { pass = true, name = "Console" })
		end
		local random = pen.random
		for i = 1, 10 do
			local p = pen:at(0, 0, 0, random:whole(0, 7) * 45)
			p:box(random:number(1.4, 2.4), random:number(0.8, 1.2), 0.5, random:number(-1.4, 1.4), random:number(3.4, high - 3), wide / 2 - 0.08 - i * 0.022, "stone~", { pass = true, name = "Stone" })
		end
		for i, y in { high * 0.3, high * 0.66 } do
			for k = 0, 1 do
				local p = pen:at(0, y, 0, i * 45 + k * 180)
				p:box(1.3, 3.6, 0.5, 0, 0, wide / 2 - 0.1, "dark", { pass = true })
				p:box(0.7, 3, 0.55, 0, 0.3, wide / 2 - 0.08, "window", { pass = true, name = "Pane" })
			end
		end
		local y = high + 5.4
		if (o.top or "roof") == "roof" then
			for i = 0, 3 do
				local p = pen:at(0, high + 2, 0, i * 90)
				p:box(2.4, 2.6, 0.5, 0, 0, wide / 2 + 0.95, "window", { pass = true, name = "Pane" })
				p:box(3.2, 0.5, 0.7, 0, 2.5, wide / 2 + 0.95, "frame", { pass = true })
				p:box(3.2, 0.5, 0.7, 0, -0.4, wide / 2 + 0.95, "frame", { pass = true })
			end
			local r = o.roof or "roof"
			pen:pyramid(wide + 5, 5, wide + 5, 0, y - 0.6, 0, r, { name = "Roof" })
			pen:pyramid(wide + 5, 5, wide + 5, 0, y - 0.6, 0, r .. "-", { ry = 45, name = "Roof" })
			pen:pyramid(wide * 0.86, wide * 1.15, wide * 0.86, 0, y + 1, 0, r, { name = "Roof" })
			pen:pyramid(wide * 0.86, wide * 1.15, wide * 0.86, 0, y + 1, 0, r .. "+", { ry = 45, name = "Roof" })
			y += 1 + wide * 1.05
		elseif o.top == "teeth" then
			teeth(pen, wide + 2.2, y, 10, "stone+")
		end
		if o.flag then
			pen:pole(6, 0.35, 0, y - 0.6, 0, "wood", { pass = true })
			pen:bar(3.6, 1.8, 0.12, 1.9, y + 4.2, 0, "cloth", { pass = true, name = "Flag" })
			pen:ball(0.7, 0, y + 5.6, 0, "gold", { pass = true })
		end
		if o.door ~= false then
			local d = pen:at(0, 0, wide / 2 - 0.1)
			d:box(6.4, 9.4, 0.8, 0, 0, 0, "stone+")
			door(d:at(0, 0, 0.56), 4.4, 8, { open = 0, trim = "frame" })
		end
	end,
}

Castle.gate = {
	say = "A gate of two towers with an arch, a wooden portcullis and banners; 14 studs wide inside.", size = { 38, 34, 14 }, folder = "Buildings", flat = 8,
	options = { text = "a name over the arch", open = "false: the grid is down", roof = "look of the roofs" },
	make = function(pen: any, o: any)
		for _, x in { -1, 1 } do
			Castle.tower.make(pen:at(x * 13, 0, 0), { high = 19, wide = 9.5, door = false, roof = o.roof, flag = true })
			for i = 0, 1 do
				local b = pen:at(x * 7.6, 0, 3.6 - i * 7.2)
				b:box(1.4, 12.5, 1.4, 0, 0, 0, "stone+", { name = "Pillar" })
			end
			-- a stepped arch
			pen:box(3.2, 1.8, 6, x * 6.6, 12.4, 0, "stone")
			pen:box(2.4, 1.6, 6.16, x * 4.4, 13.6, 0, "stone~")
			local cloth = pen:bar(2.4, 8, 0.15, x * 13, 10, 5.1, "cloth", { pass = true, name = "Banner" })
			pen:bar(1.7, 1.7, 0.14, x * 13, 5.9, 5.1, "cloth", { rz = 45, pass = true, name = "Banner" })
			pen:bar(1.2, 1.2, 0.16, x * 13, 11, 5.25, "gold", { rz = 45, pass = true, name = "Banner" })
		end
		pen:box(18, 5, 6, 0, 14.6, 0, "stone")
		pen:box(18.6, 1, 7, 0, 19.4, 0, "stone+")
		for i = 0, 4 do
			pen:box(2, 2, 1.1, -7.2 + i * 3.6, 20.4, 2.9, "stone")
		end
		local down = if o.open == false then 0 else 9.6
		for i = 0, 6 do
			pen:box(0.45, 12, 0.45, -6 + i * 2, down, 0.6, "wood-")
		end
		for i = 0, 3 do
			pen:box(13.4, 0.45, 0.4, 0, down + 1 + i * 2.6, 0.6, "wood-")
		end
		if o.text then
			Shared.framed(pen:at(0, 17, 3.3), 11, 2.4, o.text, {})
		end
		for _, x in { -1, 1 } do
			Lamps["wall-lantern"].make(pen:at(x * 7.6, 8, 4.3), {})
		end
	end,
}

Castle.keep = {
	say = "A castle keep on a rise: a tall tower, two lower ones, a hall between them, banners and lit windows. A landmark.", size = { 50, 84, 40 }, folder = "Buildings", flat = 14,
	options = { roof = "look of the roofs", high = "height of the main tower (48)" },
	make = function(pen: any, o: any)
		local high = o.high or 48
		local r = o.roof or "roof"
		-- the hall
		local W, D, H = 30, 20, 17
		pen:box(W + 4, 3, D + 4, 0, -1.6, 2, "stone-")
		pen:box(W, H, D, 0, 1, 2, "stone")
		pen:box(W + 1, 1, D + 1, 0, 9, 2, "stone+")
		pen:box(W + 1.4, 1.2, D + 1.4, 0, H + 0.6, 2, "stone+")
		roof(pen:at(0, H + 1.6, 2), W, D, { pitch = 50, over = 1.2, side = 0.8, rows = 6, look = r, ends = "stone", thick = 0.7 })
		local front = pen:at(0, 1, D / 2 + 2)
		for _, x in { -10, -5.4, 5.4, 10 } do
			front:box(2.4, 5.4, 0.6, x, 10, 0, "frame")
			front:box(1.7, 4.8, 0.7, x, 10.3, 0.05, "window", { name = "Pane", pass = true })
			front:box(1, H - 1, 1.4, x + (if x < 0 then -2.4 else 2.4), 0, 0.5, "stone-", { name = "Pillar" })
		end
		front:box(9.4, 11.4, 0.9, 0, 0, 0.2, "stone+")
		door(front:at(0, 0, 0.6), 6.4, 9.4, { open = 0, double = true, trim = "frame" })
		for _, x in { -4.3, 4.3 } do
			Lamps["wall-lantern"].make(front:at(x, 6.4, 0.62), { light = 2 })
		end
		Shared.steps(front:at(0, 0, 0.6), 12, 2, { up = 0.8, deep = 2, look = "stone", wider = 3 })
		-- towers: the tall one behind, two in front at the corners
		Castle.tower.make(pen:at(5, 0, -9), { high = high, wide = 16, door = false, roof = r, flag = true })
		Castle.tower.make(pen:at(-16, 0, 9), { high = 24, wide = 11, door = false, roof = r })
		Castle.tower.make(pen:at(17, 0, 8), { high = 19, wide = 10, door = false, roof = r })
		-- a ring of lit windows high up, seen from everywhere
		for i = 0, 7 do
			local p = pen:at(5, high * 0.8, -9, i * 45)
			p:box(1.6, 3.2, 0.6, 0, 0, 7.8, "window", { name = "Pane", pass = true })
		end
		for _, x in { -3, 3 } do
			local b = pen:at(5 + x * 0.9, high * 0.5, -0.52)
			b:bar(2.8, 14, 0.15, 0, 0, 0, "cloth", { name = "Banner", pass = true })
			b:bar(1.98, 1.98, 0.14, 0, -7, 0, "cloth", { rz = 45, name = "Banner", pass = true })
			b:bar(1.5, 1.5, 0.2, 0, 3, 0.05, "gold", { rz = 45, name = "Banner", pass = true })
		end
	end,
}

Castle.arch = {
	say = "A stone arch over a way, 12 studs wide and 13 high inside.", size = { 20, 20, 5 }, folder = "Buildings", sink = 0.6,
	options = { broken = "true: half of it has fallen", vines = "false: no leaves" },
	make = function(pen: any, o: any)
		local random = pen.random
		for _, x in { -1, 1 } do
			for i = 0, 3 do
				pen:box(3.4 - i * 0.12, 3, 4 - i * 0.1, x * 7.6, i * 3, 0, "stone~", { wob = 0.9 })
			end
			if not (o.broken and x == 1) then
				pen:bar(3.2, 3.2, 3.36, x * 6.9, 13.2, 0, "stone~", { rz = x * 22 })
				pen:bar(3.4, 3, 3.5, x * 4.7, 15.4, 0, "stone~", { rz = x * 48 })
				pen:bar(3.4, 2.8, 3.4, x * 1.9, 16.6, 0, "stone~", { rz = x * 74 })
			else
				pen:bar(3, 2.8, 3.2, 10.5, 0.9, 3.4, "stone~", { rx = 24, ry = 40 })
				pen:bar(2.6, 2.2, 2.8, 5, 0.6, 4.4, "stone~", { rz = 18, ry = 12 })
			end
			pen:box(4.4, 1, 5, x * 7.6, 11.6, 0, "stone+", { wob = 0.6 })
		end
		if o.vines ~= false then
			for i = 1, 9 do
				local s = random:number(0.9, 1.7)
				pen:bar(s, s, 0.6, -7.6 + random:number(-1.8, 1.8), random:number(2, 13), 1.9 + i * 0.045, "leaf~", { rz = random:number(0, 90), pass = true, name = "Leaves" })
			end
		end
	end,
}

Castle.ruin = {
	say = "What is left of a small temple: a floor, broken pillars, a wall with a window, fallen stones, moss.", size = { 30, 16, 26 }, folder = "Buildings", flat = 8,
	options = { columns = "how many (7)", glow = "true: a stone in the middle glows" },
	make = function(pen: any, o: any)
		local random = pen.random
		for i = -2, 2 do
			for k = -1, 1 do
				if not (i == 2 and k == 1) then
					pen:box(5.6, 0.9, 7, i * 5.7, -0.4 + random:number(-0.12, 0.12), k * 7.1, "stone~", { rx = random:number(-0.8, 0.8), rz = random:number(-0.8, 0.8), name = "Floor" })
				end
			end
		end
		local n = o.columns or 7
		for i = 1, n do
			local a = math.rad(i * 360 / n + 14)
			local x, z = math.cos(a) * 11, math.sin(a) * 8.6
			local h = if i % 3 == 0 then random:number(2.4, 4) elseif i % 3 == 1 then 11 else random:number(6, 9)
			local p = pen:at(x, 0.4, z, random:number(0, 90))
			p:box(3, 0.9, 3, 0, 0, 0, "stone+")
			p:pole(h, 2, 0, 0.8, 0, "stone~", { rz = random:number(-1.5, 1.5) })
			if h > 10 then
				p:box(2.8, 0.9, 2.8, 0, h + 0.7, 0, "stone+")
			else
				p:bar(1.5, 0.7, 1.4, 0.2, h + 0.8, 0, "stone~", { rz = random:number(-16, 16), ry = 20, pass = true })
			end
		end
		local back = pen:at(-1, 0.3, -10.6)
		back:wall(16, 8, 1.6, "stone", { { -2.2, 2.2, 3, 8 } })
		back:box(6, 2.4, 1.6, -5, 8, 0, "stone~", { wob = 0.8 })
		back:box(3, 1.6, 1.5, -6.2, 10.3, 0, "stone~", { wob = 2 })
		back:bar(3.2, 2.2, 1.9, 8, 1, 2, "stone~", { rz = 24, ry = 30 })
		for _ = 1, 7 do
			local s = random:number(1, 2)
			pen:bar(s * 1.4, s, s, random:number(-13, 13), s * 0.3, random:number(4, 13), "stone~", { rx = random:number(-30, 30), ry = random:number(0, 90), rz = random:number(-30, 30), name = "Stone" })
		end
		for _ = 1, 8 do
			pen:box(random:number(1.4, 3), 0.42, random:number(1.2, 2.4), random:number(-12, 12), 0.36, random:number(-9, 9), "moss~", { ry = random:number(0, 90), pass = true, name = "Moss" })
		end
		if o.glow then
			local p = pen:at(0, 0.5, 0, 20)
			p:box(4, 1.2, 4, 0, 0, 0, "stone+")
			local orb = p:ball(2.4, 0, 3.4, 0, "glow2", { name = "Orb", pass = true })
			pen:light(orb, "Point", { brightness = 2, range = 26 })
		end
	end,
}

Castle.stairs = {
	say = "Outdoor stairs with side walls: climbs away from the visitor.", size = { 12, 10, 16 }, folder = "Buildings",
	options = { high = "studs to climb (8)", wide = "width (10)", up = "height of a step (0.8)", deep = "depth of a step (1.5)", look = "look (stone)" },
	make = function(pen: any, o: any)
		local high, wide, up, deep, look = o.high or 8, o.wide or 10, o.up or 0.8, o.deep or 1.5, o.look or "stone"
		local n = math.max(1, math.floor(high / up + 0.5))
		up = high / n
		for i = 1, n do
			pen:box(wide, up * i + 0.6, deep + 0.05, 0, -0.6, (n / 2 - i + 0.5) * deep, look .. (if i % 2 == 0 then "+" else ""), { name = "Step" })
		end
		local long = n * deep
		for _, x in { -1, 1 } do
			local p = pen:at(x * (wide / 2 + 0.7), 0, 0)
			local slope = math.sqrt(long * long + high * high)
			p:bar(1.4, 2.6, slope + 0.6, 0, high / 2 + 0.4, 0, look .. "-", { rx = math.deg(math.atan2(high, long)) })
			p:box(2.2, 4, 2.2, 0, -0.6, long / 2 + 0.4, look .. "+", { name = "Pillar" })
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- landmarks of a town

Castle.windmill = {
	say = "A windmill with four sails that turn (tag Spin on the model Sails). A landmark for farms.", size = { 34, 54, 24 }, folder = "Buildings", flat = 10,
	options = { high = "height of the body (30)", roof = "look of the cap", speed = "turns per minute (4)" },
	make = function(pen: any, o: any)
		local high = o.high or 30
		octagon(pen, 18, 5, -1, "base")
		local n = 6
		for i = 0, n - 1 do -- the body gets narrower
			octagon(pen, 15.4 - i * 0.95, high / n + 0.05, 4 + i * (high / n), if i % 2 == 0 then "wall" else "wall+")
		end
		octagon(pen, 15.8, 0.7, 4, "trim")
		octagon(pen, 12, 0.8, 4 + high, "trim")
		for i, y in { 13, 22 } do
			for k = 0, 1 do
				local p = pen:at(0, y, 0, i * 45 - 45 + k * 180)
				window(p:at(0, 0, if i == 1 then 7.12 else 6.22), 2.6, 3.4, { lit = true }) -- on the face of the ring they sit in
			end
		end
		door(pen:at(0, 0.6, 7.6), 4.6, 8.2, { open = 0, lamp = true, reach = 1.6 })
		-- a gallery to walk on
		octagon(pen, 21, 0.6, 9.6, "plank")
		for i = 0, 7 do
			local p = pen:at(0, 10.2, 0, i * 45)
			rail(p, { -4, 0, 9.9 }, { 4, 0, 9.9 }, { high = 2.6, every = 8, look = "wood", first = false })
			p:beam({ 0, -4.4, 7.4 }, { 0, -0.4, 9.6 }, 0.5, 0.5, "wood", { pass = true })
		end
		local cap = pen:at(0, 4.8 + high, 0)
		cap:pyramid(13, 8, 13, 0, 0, 0, o.roof or "roof", { name = "Roof" })
		cap:pyramid(13, 8, 13, 0, 0, 0, (o.roof or "roof") .. "-", { ry = 45, name = "Roof" })
		cap:roll(9, 1.3, 0, 2.2, 5, "wood", { ry = 90 })
		local sails = cap:group("Sails", 0, 2.2, 9.2, 0, 0, 12)
		sails:ball(2, 0, 0, 0, "wood", { name = "Hub" })
		for i = 0, 3 do
			local s = sails:at(0, 0, 0, 0, 0, i * 90)
			s:box(0.7, 16.5, 0.5, 0, 0, 0, "wood", { pass = true, name = "Arm" })
			s:box(3.6, 12.6, 0.16, 1.9, 3.4, 0.1, "cloth2", { pass = true, name = "Sail" })
			for k = 0, 4 do
				s:box(4, 0.28, 0.6, 1.8, 3.6 + k * 3, 0, "wood", { pass = true })
			end
			s:box(0.28, 12.7, 0.5, 3.7, 3.35, 0, "wood", { pass = true })
		end
		sails:tag(sails.model, "Spin", { PerMinute = o.speed or 4, Axis = "Z" })
	end,
}

Castle["clock-tower"] = {
	say = "A square tower with four clock faces, a bell and a pointed roof. A landmark for squares.", size = { 18, 66, 18 }, folder = "Buildings", flat = 8,
	options = { high = "height of the body (38)", roof = "look of the roof", time = "hour on the clock (4)", text = "a name over the door" },
	make = function(pen: any, o: any)
		local high, S = o.high or 38, 13
		pen:box(S + 4, 2.4, S + 4, 0, -1, 0, "base")
		pen:box(S, high, S, 0, 1, 0, "wall")
		for _, y in { 1, high * 0.34, high * 0.68 } do
			pen:box(S + 1.2, 1, S + 1.2, 0, y, 0, "trim")
		end
		for _, x in { -1, 1 } do
			for _, z in { -1, 1 } do
				pen:box(1.7, high, 1.7, x * (S / 2 - 0.3), 1, z * (S / 2 - 0.3), "trim")
			end
		end
		for i = 0, 3 do
			local f = pen:at(0, 1, 0, i * 90):at(0, 0, S / 2)
			window(f:at(0, high * 0.42, 0), 3.4, 6, { lit = true })
			-- the clock
			local c = f:at(0, high * 0.84, 0)
			c:pole(0.8, 9, 0, -0.4, 0.1, "trim", { rx = 90, name = "Ring" })
			c:pole(0.9, 7.8, 0, -0.45, 0.12, "paper", { rx = 90, name = "Face" })
			for k = 0, 11 do
				local a = math.rad(k * 30)
				c:bar(0.35, if k % 3 == 0 then 1.1 else 0.6, 0.14, math.sin(a) * 3.2, math.cos(a) * 3.2, 0.6, "dark", { rz = -k * 30, pass = true, name = "Mark" })
			end
			local hour = o.time or 4
			c:at(0, 0, 0.66, 0, 0, -hour * 30):box(0.5, 2.1, 0.14, 0, -0.3, 0, "dark", { pass = true, name = "Hand" })
			c:at(0, 0, 0.76, 0, 0, -((hour % 1) * 360)):box(0.35, 3, 0.14, 0, -0.4, 0, "dark", { pass = true, name = "Hand" })
			-- the open floor of the bell
			f:at(0, high, -0.8):box(1.2, 7, 1.2, S / 2 - 0.7, 1, 0, "trim")
			f:at(0, high, -0.8):bar(S - 1, 1.2, 1, 0, 8, 0, "trim")
			f:at(0, high, -0.8):box(S - 1, 1.6, 0.6, 0, 1, 0, "wall")
		end
		pen:box(S + 2, 1.2, S + 2, 0, high + 0.8, 0, "trim")
		pen:box(S - 1, 0.8, 0.8, 0, high + 8.7, 0, "trim")
		pen:box(0.5, 2, 0.5, 0, high + 6.8, 0, "dark")
		pen:pole(3, 3.4, 0, high + 4, 0, "gold", { name = "Bell" })
		pen:pole(0.7, 4.4, 0, high + 3.4, 0, "gold", { name = "Bell" })
		pen:box(S + 2.4, 1, S + 2.4, 0, high + 9.6, 0, "trim")
		local r = o.roof or "roof"
		pen:pyramid(S + 4, 4, S + 4, 0, high + 10.4, 0, r, { name = "Roof" })
		pen:pyramid(S - 1, 15, S - 1, 0, high + 12.6, 0, r, { name = "Roof" })
		pen:pole(3.4, 0.4, 0, high + 26.6, 0, "gold", { pass = true })
		pen:ball(1.2, 0, high + 29.6, 0, "gold", { pass = true })
		door(pen:at(0, 1.4, S / 2 + 0.2), 5.4, 8.6, { open = 0, lamp = true })
		if o.text then
			Shared.framed(pen:at(0, 13, S / 2 + 0.7), 9, 2, o.text, {})
		end
	end,
}

Castle.statue = {
	say = "A stone figure on a high foot, with a plate to read.", size = { 10, 20, 10 }, folder = "Buildings", sink = 0.4,
	options = { text = "words on the plate", pose = "pose of the figure: wave, hold, point or stand", s = "size of the figure (2)", look = "look (stone)" },
	make = function(pen: any, o: any)
		local look = o.look or "stone"
		pen:box(10, 1, 10, 0, 0, 0, look .. "-")
		pen:box(8, 1, 8, 0, 1, 0, look)
		pen:box(5.4, 5, 5.4, 0, 2, 0, look)
		pen:box(6.4, 0.8, 6.4, 0, 6.6, 0, look .. "+")
		local plate = pen:box(4, 2, 0.4, 0, 3.4, 2.6, "gold", { name = "Plate" })
		pen:text(plate, "Back", o.text or "TO ALL WHO CAME BACK", { color = "3A2A18" })
		local figure = pen:at(0, 7.4, 0):sized(o.s or 2):dressed({ skin = look .. "+", hair = look, shirt = look, pants = look .. "-", hat = look, dark = look .. "-", wood = look, cloth = look, accent = look .. "+", gold = "gold" })
		People.person.make(figure, { pose = o.pose or "hold", hat = "none", face = "none", item = "staff", stone = true }, nil)
	end,
}

Castle.octagon = { hidden = true, make = octagon }
Castle.along = { hidden = true, make = along }
return Castle

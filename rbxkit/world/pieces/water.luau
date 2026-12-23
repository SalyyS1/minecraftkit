--!strict
-- @part world/pieces/water | docks, boats, bridges, a lighthouse and things of the shore | needs world/pen, world/pieces/shared
--
-- The sea has its level in w:land{ water = 0 }. Boats and buoys float at that level when y is missing; a dock keeps its
-- boards 3.4 studs above it, so that players climb out by its ladder and nobody drowns under it.

local Shared = require("./shared")
local Lamps = require("./lamps")
local Props = require("./props")

local Water: { [string]: any } = {}

-- The door of a round tower with the radius r.
local function towerDoor(pen: any, r: number)
	local d = pen:at(0, 3, r - 0.5)
	d:box(6.6, 9.6, 1.4, 0, -0.6, 0, "trim")
	Shared.door(d:at(0, -0.2, 0.5), 4.4, 8, { open = 0, lamp = true })
	Shared.steps(d:at(0, -0.2, 0.7), 8, 3, { up = 0.85, deep = 1.5, look = "stone", wider = 1 })
end

local function level(o: any, w: any): number
	return o.level or (w and w.ground and w.ground.water) or 0
end

Water.dock = {
	say = "A wooden dock from the shore over the water, with piles, a ladder and lamps; it runs from `from` to `to`.", size = { 10, 22, 40 }, line = true, air = true, folder = "Buildings",
	options = { from = "{ x, z } on land", to = "{ x, z } over water", wide = "width (8.4)", high = "boards above the water (3.4)", lamps = "false: none", head = "width of a platform at the end (0 = none)", level = "level of the water" },
	make = function(pen: any, o: any, w: any)
		local random = pen.random
		local a, b = o.from or { o.x or 0, o.z or 0 }, o.to or { o.x or 0, (o.z or 0) + 40 }
		local dx, dz = b[1] - a[1], b[2] - a[2]
		local long = math.sqrt(dx * dx + dz * dz)
		if w.ground then
			w.ground:paint({ material = w.style.terrain.shore or "Ground", points = { a, b }, wide = (o.wide or 8.4) + 2, ragged = 0.4 })
		end
		local wide, sea = o.wide or 8.4, level(o, w)
		local y = sea + (o.high or 3.4)
		-- z runs from the shore to the end
		local p = pen:at(a[1], y, a[2], math.deg(math.atan2(dx, dz)))
		local n = math.floor(long / 1.7)
		for i = 0, n - 1 do
			p:box(wide + random:number(-0.35, 0.35), 0.4, long / n - 0.12, random:number(-0.12, 0.12), -0.4, (i + 0.5) * long / n, "plank~", { ry = random:number(-1.3, 1.3), name = "Plank" })
		end
		for _, x in { -1, 1 } do
			p:box(0.6, 0.7, long, x * (wide / 2 - 0.7), -1.1, long / 2, "wood", { name = "Beam" })
		end
		local piles = math.max(2, math.floor(long / 9 + 0.5))
		for i = 0, piles do
			local z = 1 + i * (long - 2) / piles
			for _, x in { -1, 1 } do
				p:pole(y - sea + 13, 1.1, x * (wide / 2 + 0.1), -(y - sea) - 11, z, "wood", { rz = random:number(-1, 1) })
				if i > 0 then
					p:pole(0.35, 1.45, x * (wide / 2 + 0.1), 2, z, "wood-", { pass = true })
					p:pole(0.5, 1.3, x * (wide / 2 + 0.1), 1, z, "rope", { name = "Rope", pass = true })
				end
			end
			if i > 0 and i < piles and o.ropes ~= false then
				local z2 = 1 + (i + 1) * (long - 2) / piles
				p:rope({ -(wide / 2 + 0.1), 1.4, z }, { -(wide / 2 + 0.1), 1.4, z2 }, 0.7, 4, 0.22, "rope")
			end
		end
		if (o.head or 0) > 0 then
			local hw = o.head
			local m = math.floor(hw / 2.4)
			for i = 0, m - 1 do
				p:box(hw / m - 0.12, 0.42, 11 + random:number(-0.3, 0.3), -hw / 2 + (i + 0.5) * hw / m, -0.4 + (i % 2) * 0.04, long + 5.7, "plank~", { name = "Plank" })
			end
			local hx, _, hz = p:point(0, 0, long + 5.7) -- people walk on the head as well
			table.insert(w.decks, { x = hx, z = hz, y = y, hw = hw / 2, hd = 5.5, turn = math.deg(math.atan2(dx, dz)), far = hw * hw / 4 + 31 })
			for _, x in { -1, 1 } do
				p:box(0.6, 0.7, 11, x * (hw / 2 - 0.8), -1.12, long + 5, "wood", { name = "Beam" })
				for _, z in { long + 0.8, long + 10 } do
					p:pole(y - sea + 13, 1.2, x * (hw / 2 - 0.2), -(y - sea) - 11, z, "wood")
				end
			end
			long += 10.4
		end
		-- a ladder into the water
		local side = p:at(wide / 2 + 0.3, 0, long * 0.72, 90)
		if (o.head or 0) > 0 then
			side = p:at(0, 0, long + 0.4, 0)
		end
		for _, x in { -1, 1 } do
			side:box(0.3, y - sea + 4.6, 0.3, x, -(y - sea) - 3, 0.1, "wood", { name = "Ladder" })
		end
		for i = 0, 4 do
			side:box(2, 0.3, 0.3, 0, -1.2 - i * 1.2, 0.1, "wood", { name = "Ladder" })
		end
		if o.lamps ~= false then
			Lamps["post-lantern"].make(p:at(-(wide / 2 - 0.4), 0, long * 0.34, 0), { high = 9 })
			-- at the end the lamp stands beside the way and not on the head: those who arrive look over it
			local big = (o.head or 0) > 0
			Lamps["post-lantern"].make(p:at(wide / 2 - 0.4, 0, if big then long * 0.66 else long - 1.4, 180), { high = 9 })
		end
		table.insert(w.decks, { strip = Shared.line({ a, { a[1] + dx / math.sqrt(dx * dx + dz * dz) * long, a[2] + dz / math.sqrt(dx * dx + dz * dz) * long } }), half = wide / 2, y = y })
	end,
}

-- The hull of a boat along z, bow at +z. l = length, w = width. Gives the height of the rim.
local function hull(pen: any, l: number, w: number, h: number, look: string, rim: string)
	pen:box(w * 0.78, 0.4, l * 0.74, 0, 0, -l * 0.06, "plank")
	for _, x in { -1, 1 } do
		pen:bar(0.35, h, l * 0.7, x * w * 0.46, h / 2 + 0.1, -l * 0.08, look, { rz = x * -13, name = "Hull" })
		pen:bar(0.6, 0.3, l * 0.71, x * w * 0.53, h + 0.15, -l * 0.08, rim)
		-- the sides bend to the bow in two steps
		local a, b, c = { x * w * 0.46, h / 2 + 0.1, l * 0.26 }, { x * w * 0.3, h / 2 + 0.25, l * 0.4 }, { 0, h / 2 + 0.6, l * 0.53 }
		pen:beam(a, b, h, 0.35, look, { more = 0.35, name = "Hull" })
		pen:beam(b, c, h, 0.35, look, { more = 0.3, name = "Hull" })
		pen:beam({ x * w * 0.53, h + 0.15, l * 0.265 }, { x * w * 0.34, h + 0.32, l * 0.41 }, 0.3, 0.6, rim, { more = 0.3 })
		pen:beam({ x * w * 0.34, h + 0.32, l * 0.41 }, { 0, h + 0.66, l * 0.55 }, 0.3, 0.6, rim, { more = 0.3 })
	end
	pen:box(w * 0.5, 0.4, l * 0.2, 0, 0.06, l * 0.34, "plank")
	pen:bar(w * 0.94, h, 0.4, 0, h / 2 + 0.1, -l * 0.43, look, { rx = -8, name = "Hull" })
	pen:bar(w * 1.04, 0.3, 0.7, 0, h + 0.15, -l * 0.44, rim)
end

Water.boat = {
	say = "A small rowing boat with two benches and oars.", size = { 6, 4, 13 }, folder = "Props", lazy = 25, air = true,
	options = { look = "look of the hull (cloth)", beached = "true: it lies on the sand, tilted", level = "level of the water" },
	make = function(pen: any, o: any, w: any)
		local look = o.look or "accent:WoodPlanks"
		local y = 0
		if o.y == nil then
			y = if o.beached then (w:height(o.x or 0, o.z or 0) or 0) + 0.2 else level(o, w) - 0.7
		end
		local p = pen:at(0, y, 0, 0, if o.beached then 3 else 0, if o.beached then 11 else pen.random:number(-3, 3))
		hull(p, 12, 4.8, 1.9, look, "white:WoodPlanks")
		for _, z in { -3, 0.6 } do
			p:box(4.4, 0.3, 1.3, 0, 1.1, z, "plank", { name = "Bench" })
		end
		for _, x in { -1, 1 } do
			local oar = p:at(x * 1.4, 1.75, -0.6, x * 7, 88)
			oar:pole(7.4, 0.28, 0, -4, 0, "wood", { pass = true, name = "Oar" })
			oar:box(0.9, 1.8, 0.16, 0, -5.4, 0, "wood", { pass = true, name = "Oar" })
		end
		p:pole(0.5, 1.2, 0, 0.45, 3.4, "rope", { pass = true, name = "Rope" })
	end,
}

Water.sailboat = {
	say = "A fishing boat with a mast, a sail, a cabin and nets.", size = { 9, 27, 26 }, folder = "Buildings", air = true, lazy = 10,
	options = { look = "look of the hull (accent2)", sail = "false: the sail is rolled up", level = "level of the water", light = "false: no lamp" },
	make = function(pen: any, o: any, w: any)
		local y = if o.y == nil then level(o, w) - 1.6 else 0
		local p = pen:at(0, y, 0, 0, 0, pen.random:number(-1.5, 1.5))
		hull(p, 25, 8.4, 4, o.look or "accent2:WoodPlanks", "white:WoodPlanks")
		p:box(7, 0.4, 17, 0, 2.5, -2, "plank", { name = "Deck" })
		p:box(4.4, 0.4, 5, 0, 2.6, 8, "plank", { name = "Deck" })
		-- cabin
		p:box(5, 4.6, 5.4, 0, 2.9, -6.6, "white:WoodPlanks", { name = "Cabin" })
		p:box(6, 0.5, 6.6, 0, 7.5, -6.6, "accent:WoodPlanks", { name = "Cabin" })
		p:box(3.4, 1.7, 0.2, 0, 5, -3.85, "glass", { name = "Pane", pass = true })
		for _, x in { -1, 1 } do
			p:box(0.2, 1.7, 3, x * 2.55, 5, -6.6, "glass", { name = "Pane", pass = true })
		end
		-- mast and sail
		p:pole(23, 0.8, 0, 2.6, 0.6, "wood", { name = "Mast" })
		p:roll(11, 0.45, 0, 7, -4, "wood", { ry = 90, name = "Boom" })
		if o.sail ~= false then
			p:wedge(0.18, 15.4, 9.4, 0, 7.4, -4.3, "cloth2", { pass = true, name = "Sail" })
			p:wedge(0.2, 4.2, 2.6, 0, 7.4, -1, "accent", { pass = true, name = "Sail" })
			p:wedge(0.18, 12, 7.6, 0, 6, 5.4, "cloth2-", { ry = 180, pass = true, name = "Sail" })
		else
			p:roll(9, 1.1, 0, 7.7, -4, "cloth2", { ry = 90, name = "Sail", pass = true })
		end
		p:tube({ 0, 25.2, 0.6 }, { 0, 4.6, 12.6 }, 0.12, "rope", { pass = true, name = "Rope" })
		p:tube({ 0, 25.2, 0.6 }, { 0, 4.3, -10.6 }, 0.12, "rope", { pass = true, name = "Rope" })
		p:bar(1.9, 1.1, 0.1, 1, 25, 0.6, "accent", { pass = true, name = "Flag" })
		Props.crate.make(p:at(1.9, 2.9, 4.4, 14):sized(0.62), {})
		Props.barrel.make(p:at(-2, 2.9, 3.4):sized(0.6), {})
		for i = 1, 4 do
			p:egg(1.7, 0.7, 1.4, -1.6 + i * 0.7, 3.2, 1.8 + (i % 2) * 0.8, "rope~", { pass = true, name = "Net" })
		end
		if o.light ~= false then
			local lamp = p:box(0.6, 0.8, 0.6, 0, 8.2, -3.8, "glow", { pass = true, name = "Lamp" })
			pen:light(lamp, "Point", { brightness = 1.4, range = 18 })
		end
	end,
}

Water.buoy = {
	say = "A red and white buoy with a light.", size = { 3, 6, 3 }, folder = "Props", air = true, options = { level = "level of the water" },
	make = function(pen: any, o: any, w: any)
		local y = if o.y == nil then level(o, w) - 0.6 else 0
		local p = pen:at(0, y, 0, 0, pen.random:number(-7, 7), pen.random:number(-7, 7))
		p:pole(1.7, 3, 0, 0, 0, "accent")
		p:pole(0.7, 3.06, 0, 0.6, 0, "white")
		p:pole(2.4, 0.5, 0, 1.7, 0, "dark")
		local lamp = p:ball(0.9, 0, 4.4, 0, "glow", { pass = true, name = "Lamp" })
		p:light(lamp, "Point", { brightness = 1.2, range = 14 })
	end,
}

-- ----------------------------------------------------------------------------------------------- bridges

Water.bridge = {
	say = "An arched bridge of stone or wood between two banks, from `from` to `to`.", size = { 14, 12, 40 }, line = true, air = true, folder = "Buildings",
	options = { from = "{ x, z }", to = "{ x, z }", wide = "width (11)", rise = "how much higher the middle is (4)", kind = "stone or wood (stone)", lamps = "false: none" },
	make = function(pen: any, o: any, w: any)
		local a, b = o.from or { o.x or 0, (o.z or 0) - 20 }, o.to or { o.x or 0, (o.z or 0) + 20 }
		local dx, dz = b[1] - a[1], b[2] - a[2]
		local long = math.sqrt(dx * dx + dz * dz)
		local wide, rise, wood = o.wide or 11, o.rise or 4, o.kind == "wood"
		local ya, yb = o.y or w:height(a[1], a[2]) or 0, o.y or w:height(b[1], b[2]) or 0
		local p = pen:at(a[1], 0, a[2], math.deg(math.atan2(dx, dz)))
		local n = math.max(6, math.floor(long / (if wood then 2 else 3.4) + 0.5))
		local function at(t: number): number
			return ya + (yb - ya) * t + rise * 4 * t * (1 - t) + 0.1
		end
		for i = 0, n - 1 do
			local t0, t1 = i / n, (i + 1) / n
			local y0, y1 = at(t0), at(t1)
			local z0, z1 = t0 * long, t1 * long
			local look = if wood then "plank~" else "stone~"
			p:beam({ 0, (y0) - 0.35, z0 }, { 0, y1 - 0.35, z1 }, 0.7, wide + (if wood then p.random:number(-0.3, 0.3) else 0), look, { more = if wood then -0.12 else 0.12, name = "Deck" })
			if not wood then
				for _, x in { -1, 1 } do
					p:beam({ x * (wide / 2 - 0.2), y0 + 0.9, z0 }, { x * (wide / 2 - 0.2), y1 + 0.9, z1 }, 2.6, 1.2, "stone~", { more = 0.12 })
					p:beam({ x * (wide / 2 - 0.2), y0 + 2.4, z0 }, { x * (wide / 2 - 0.2), y1 + 2.4, z1 }, 0.5, 1.7, "stone+", { more = 0.16 })
				end
				-- the arch below: blocks that reach down less in the middle
				local tm = (t0 + t1) / 2
				local drop = 7.5 * (2 * tm - 1) ^ 2 + 1.4
				p:box(wide - 1, drop, z1 - z0, 0, at(tm) - 0.7 - drop, (z0 + z1) / 2, "stone~-", { name = "Arch" })
			end
		end
		if wood then
			local k = math.max(2, math.floor(long / 7 + 0.5))
			for _, x in { -1, 1 } do
				for i = 0, k do
					local t = i / k
					p:box(0.7, 4.8, 0.7, x * (wide / 2 - 0.1), at(t) - 1, math.clamp(t * long, 0.4, long - 0.4), "wood", { name = "Post" })
					if i < k then
						local t1 = (i + 1) / k
						for _, up in { 3.3, 1.8 } do
							p:beam({ x * (wide / 2 - 0.1), at(t) + up, t * long }, { x * (wide / 2 - 0.1), at(t1) + up, t1 * long }, 0.4, 0.4, "wood", { name = "Rail" })
						end
						p:beam({ x * (wide / 2 - 1), at(t) - 0.9, t * long }, { x * (wide / 2 - 1), at(t1) - 0.9, t1 * long }, 0.8, 0.7, "wood", { name = "Beam", more = 0.4 })
					end
				end
			end
		else
			for _, x in { -1, 1 } do
				for _, z in { 0.8, long - 0.8 } do
					local y = at(z / long)
					p:box(2.4, 5.4, 2.4, x * (wide / 2 - 0.1), y - 1.2, z, "stone+", { name = "Pillar" })
					p:pyramid(2.8, 0.9, 2.8, x * (wide / 2 - 0.1), y + 4.2, z, "stone-", { name = "Pillar" })
				end
			end
		end
		if o.lamps ~= false then
			for _, side in { { -1, 0.8 }, { 1, long - 0.8 } } do
				Lamps["ground-lantern"].make(p:at(side[1] * (wide / 2 - 0.1), at(side[2] / long) + (if wood then 3.8 else 4.7), side[2]), { s = 1.2, light = 2, range = 22 })
			end
		end
		local mid = {}
		for i = 0, 8 do
			table.insert(mid, at(i / 8))
		end
		table.insert(w.decks, { strip = Shared.line({ a, b }), half = wide / 2 - 0.8, y = math.max(ya, yb), rise = mid })
		table.insert(w.ways, { way = Shared.line({ a, b }), width = wide, kind = "bridge", points = { a, b }, main = true })
	end,
}

-- ----------------------------------------------------------------------------------------------- lighthouse

Water.lighthouse = {
	say = "A white and red lighthouse on a stone foot, with a gallery and a light that turns (tag Spin on Beam). The landmark of every coast.", size = { 24, 70, 24 }, folder = "Buildings", flat = 8,
	options = { high = "height of the tower (46)", stripe = "look of the stripes (accent)", house = "false: no small house beside it" },
	make = function(pen: any, o: any)
		local high, stripe = o.high or 46, o.stripe or "accent"
		pen:pole(3.6, 21, 0, -1.6, 0, "base")
		pen:pole(1.2, 18.6, 0, 1.8, 0, "stone+")
		local n = 6
		for i = 0, n - 1 do
			pen:pole(high / n + 0.02, 14.4 - i * 1.05, 0, 3 + i * high / n, 0, if i % 2 == 0 then "white" else stripe, { name = "Tower" })
			if i > 0 then
				pen:pole(0.5, 14.9 - (i - 0.5) * 1.05, 0, 2.8 + i * high / n, 0, "white-", { name = "Ring" })
			end
		end
		towerDoor(pen, 14.4 / 2)
		for i, y in { 14, 24, 34 } do
			local a = i * 110 - 60
			local p = pen:at(0, y, 0, a):at(0, 0, 6.6 - i * 0.62)
			p:box(2.4, 3.8, 1, 0, 0, 0, "trim", { pass = true })
			p:box(1.6, 3, 1.1, 0, 0.4, 0.04, "window", { name = "Pane", pass = true })
		end
		-- gallery and lantern room
		local top = pen:at(0, 3 + high, 0)
		top:pole(1, 13.4, 0, 0, 0, "dark")
		top:pole(0.8, 11, 0, -0.8, 0, "white-")
		for i = 0, 9 do
			local p = top:at(0, 1, 0, i * 36)
			p:box(0.25, 2.8, 0.25, 0, 0, 6.3, "dark", { pass = true, name = "Rail" })
			p:box(4.1, 0.25, 0.25, 0, 2.7, 6.05, "dark", { ry = 0, name = "Rail" })
		end
		top:pole(1.2, 8, 0, 1, 0, "white")
		top:pole(5.4, 7, 0, 2.2, 0, "glass", { name = "Glass", Transparency = 0.6 })
		for i = 0, 5 do
			top:at(0, 2.2, 0, i * 60):box(0.4, 5.4, 0.4, 0, 0, 3.5, "dark", { pass = true })
		end
		local lamp = top:pole(2.8, 2.6, 0, 3.4, 0, "glow", { name = "Light", pass = true })
		pen:light(lamp, "Point", { brightness = 3, range = 50 })
		top:pole(0.8, 8.8, 0, 7.6, 0, "dark")
		top:pyramid(7.8, 4.4, 7.8, 0, 8.4, 0, stripe, { name = "Roof" })
		top:pyramid(7.8, 4.4, 7.8, 0, 8.4, 0, stripe .. "-", { ry = 45, name = "Roof" })
		top:ball(1.2, 0, 13.2, 0, "gold", { pass = true })
		-- two clear cones of light that a script can turn
		local beam = top:group("Beam", 0, 4.8, 0, 35)
		for _, s in { -1, 1 } do
			beam:beam({ s * 2, 0, 0 }, { s * 26, 0, 0 }, 1.6, 1.6, "glow:SmoothPlastic", { Transparency = 0.9, pass = true, name = "Ray", CastShadow = false })
			beam:beam({ s * 2, 0, 0 }, { s * 52, 0, 0 }, 2.8, 2.8, "glow:SmoothPlastic", { Transparency = 0.94, pass = true, name = "Ray", CastShadow = false })
			beam:beam({ s * 2, 0, 0 }, { s * 84, 0, 0 }, 4.4, 4.4, "glow:SmoothPlastic", { Transparency = 0.965, pass = true, name = "Ray", CastShadow = false })
		end
		beam:tag(beam.model, "Spin", { PerMinute = 5, Axis = "Y" })
		if o.house ~= false then
			local h = pen:at(11.4, 1, 2, 0)
			h:box(11, 9, 10, 0, 0, 0, "white")
			h:box(11.6, 1, 10.6, 0, -0.4, 0, "base")
			Shared.roof(h:at(0, 9, 0), 11, 10, { pitch = 38, over = 1.2, side = 1, rows = 4, look = stripe, ends = "white" })
			Shared.window(h:at(1.6, 3.2, 5), 3, 3.4, { lit = true, shutters = true })
			Shared.window(h:at(5.5, 3.2, 0, 90), 3, 3.4, { lit = true })
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- the shore

Water["net-rack"] = {
	say = "Nets that dry on a wooden rack, with floats.", size = { 11, 7, 3 }, folder = "Props", lazy = 25, options = {},
	make = function(pen: any)
		local random = pen.random
		for _, x in { -4.6, 4.6 } do
			pen:beam({ x, 0, -1.4 }, { x, 6.4, 0 }, 0.4, 0.4, "wood")
			pen:beam({ x, 0, 1.4 }, { x, 6.4, 0 }, 0.4, 0.4, "wood")
		end
		pen:roll(10.4, 0.5, 0, 6.2, 0, "wood")
		for i = 0, 6 do
			pen:bar(0.16, random:number(4, 5.4), 0.16, -3.9 + i * 1.3, 3.8, 0.1, "rope", { rz = random:number(-5, 5), pass = true, name = "Net" })
		end
		for i = 0, 3 do
			pen:beam({ -4, 5.4 - i * 1.15, 0.12 }, { 4, 5.2 - i * 1.15 + random:number(-0.3, 0.3), 0.12 }, 0.14, 0.14, "rope", { pass = true, name = "Net" })
		end
		for i = 0, 4 do
			pen:ball(0.75, -3.4 + i * 1.7, 1.6 + random:number(-0.2, 0.3), 0.2, if i % 2 == 0 then "accent" else "white", { pass = true, name = "Float" })
		end
	end,
}

Water["fish-crates"] = {
	say = "Flat boxes with fish on ice.", size = { 7, 3, 5 }, folder = "Props", lazy = 30, options = {},
	make = function(pen: any)
		local random = pen.random
		for i, p in { { -1.8, 0, 0, 6 }, { 1.7, 0, 0.3, -9 }, { -0.4, 1.3, -0.2, 14 } } do
			local b = pen:at(p[1], p[2], p[3], p[4])
			b:box(3.2, 1.1, 2.4, 0, 0, 0, "plank~")
			b:box(2.8, 0.2, 2, 0, 1, 0, "white", { pass = true, name = "Ice" })
			if i ~= 1 then
				for k = -1, 1 do
					b:egg(0.6, 0.35, 1.7, k * 0.8, 1.3, random:number(-0.1, 0.1), if k == 0 then "accent2" else "metal", { ry = random:number(-12, 12), pass = true, name = "Fish" })
					b:bar(0.5, 0.1, 0.4, k * 0.8, 1.3, -1, "metal-", { ry = 45, pass = true, name = "Tail" })
				end
			end
		end
	end,
}

Water["water-wheel"] = {
	say = "A mill wheel for the side of a house at a river (tag Spin on Wheel).", size = { 5, 16, 16 }, folder = "Buildings", air = true, options = { r = "radius (7.6)", level = "level of the water" },
	make = function(pen: any, o: any, w: any)
		local r = o.r or 7.6
		local y = if o.y == nil then level(o, w) + r - 1.6 else 0
		local wheel = pen:group("Wheel", 0, y, 0)
		wheel:roll(5.4, 1.2, 0, 0, 0, "wood", { name = "Axle" })
		for i = 0, 7 do
			local p = wheel:at(0, 0, 0, 0, i * 45)
			for _, x in { -1.6, 1.6 } do
				p:box(0.4, r, 0.5, x, 0, 0, "wood", { pass = true })
				p:bar(0.4, 0.7, r * 0.8, x, r * 0.94, 0, "wood-", { pass = true })
			end
			p:box(4, 1.9, 0.3, 0, r - 1.2, 0, "plank~", { pass = true, name = "Board" })
		end
		wheel:tag(wheel.model, "Spin", { PerMinute = 5, Axis = "X" })
	end,
}

return Water

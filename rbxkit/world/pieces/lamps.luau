--!strict
-- @part world/pieces/lamps | lamps for every style: each has a glowing part AND a light in the same colour | needs world/pen
--
-- Rule of the engine: a part of Neon glows but lights nothing. So the glowing part always holds the light object.
-- Values follow the official open places (data/measures.json, "lamps"): street lamp 4 / 12, lantern 1.3 / 11,
-- camp fire 2.6 / 24. Most lamps throw no shadows: shadows cost, and the sun or one big fire gives enough of them.
-- off = true builds the lamp without light. Every lamp model has the tag Lamp.

local Lamps: { [string]: any } = {}

local COMMON = { off = "true: no light", light = "brightness", range = "reach in studs", shadows = "true: throws shadows (costly)" }
local function options(more: { [string]: string }?): { [string]: string }
	local all = table.clone(COMMON)
	for key, value in more or {} do
		all[key] = value
	end
	return all
end

local function shine(pen: any, part: any, o: any, kind: string, values: { [string]: any })
	if not o.off then
		values.brightness = o.light or values.brightness
		values.range = o.range or values.range
		values.shadows = o.shadows
		pen:light(part, kind, values)
	end
	pen.model:AddTag("Lamp")
end

-- A small lantern whose middle hangs at the pen: cap, glass, tray, four bars.
local function lantern(pen: any, s: number, look: string?): any
	pen:pyramid(1.5 * s, 0.6 * s, 1.5 * s, 0, 0.62 * s, 0, "dark", { pass = true })
	pen:box(1.4 * s, 0.16 * s, 1.4 * s, 0, 0.5 * s, 0, "dark", { pass = true })
	local glass = pen:bar(0.86 * s, 1.1 * s, 0.86 * s, 0, 0, 0, look or "flame", { name = "Light", pass = true })
	for _, x in { -1, 1 } do
		for _, z in { -1, 1 } do
			pen:bar(0.14 * s, 1.1 * s, 0.14 * s, x * 0.55 * s, 0, z * 0.55 * s, "dark", { pass = true })
		end
	end
	pen:box(1.3 * s, 0.18 * s, 1.3 * s, 0, -0.72 * s, 0, "dark", { pass = true })
	return glass
end

-- A post of a hand's width more than a stud in a stone foot, an arm with a brace, a lantern that hangs: nothing thin near the player.
local function post(pen: any, high: number, o: any, how: any)
	local random = pen.random
	local p = pen:at(0, 0, 0, 0, random:number(-1.6, 1.6), random:number(-1.6, 1.6))
	pen:form("stone", 2.7, 1.8, 2.7, 0, 0.6, 0, "stone~", { name = "Foot", ry = random:number(0, 90) })
	p:box(1.25, high, 1.25, 0, 0.3, 0, how.wood or "frame", { name = "Post" })
	p:box(1.7, 0.45, 1.7, 0, high + 0.2, 0, (how.wood or "frame") .. "-", { pass = true })
	for _, side in if o.double then { 1, -1 } else { 1 } do
		p:beam({ side * -0.7, high - 0.9, 0 }, { side * 3.3, high - 0.6, 0 }, 0.75, 0.7, how.wood or "frame")
		p:beam({ side * 0.4, high - 3.2, 0 }, { side * 2.2, high - 1, 0 }, 0.55, 0.5, how.wood or "frame", { pass = true })
		p:box(0.18, 0.9, 0.18, side * 2.6, high - 1.8, 0, "dark", { pass = true })
		shine(pen, lantern(p:at(side * 2.6, high - 3.1, 0), 1.5), o, "Point", { brightness = how.brightness or 1.3, range = how.range or 24 })
	end
end

Lamps["post-lantern"] = {
	say = "A thick wooden post with an arm and a hanging lantern.", size = { 5, 10, 2.7 }, folder = "Lights", stem = 1.2, sink = 0.2, options = options({ high = "height (9.6)", double = "true: an arm on both sides" }),
	make = function(pen: any, o: any)
		post(pen, o.high or 9.6, o, { wood = "wood" })
	end,
}

Lamps["iron-lantern"] = {
	say = "A hewn post in a stone foot with a large hanging lantern, for old towns.", size = { 5, 11, 2.7 }, folder = "Lights", stem = 1.2, sink = 0.2, options = options({ high = "height (10.6)", double = "true: an arm on both sides" }),
	make = function(pen: any, o: any)
		post(pen, o.high or 10.6, o, {})
	end,
}

Lamps["hook-lantern"] = {
	say = "A leaning post with a lantern, for paths through a wood.", size = { 5, 10, 2.7 }, folder = "Lights", stem = 1.1, sink = 0.3, vary = 0.08, options = options({ high = "height (9)" }),
	make = function(pen: any, o: any)
		post(pen, o.high or 9, o, { wood = "wood", brightness = 1.6, range = 28 })
	end,
}

Lamps["ground-lantern"] = {
	say = "A lantern that stands on the ground, a step or a table.", size = { 1.6, 2.4, 1.6 }, folder = "Lights", stem = 0.8, free = true, options = options({ s = "size (1)" }),
	make = function(pen: any, o: any)
		local s = o.s or 1
		shine(pen, lantern(pen:at(0, 0.71 * s, 0), s), o, "Point", { brightness = 1.4, range = 14 })
		pen:bar(0.9 * s, 0.1, 0.1, 0, 2 * s, 0, "dark", { pass = true })
	end,
}

Lamps["wall-lantern"] = {
	say = "A lantern on an iron arm for walls: give y, the wall is behind it.", size = { 1.6, 2.6, 2.6 }, folder = "Lights", pass = true, options = options(),
	make = function(pen: any, o: any)
		pen:bar(0.7, 1.6, 0.2, 0, 0.4, 0.1, "dark", { pass = true })
		pen:bar(0.22, 0.22, 1.6, 0, 1, 0.9, "dark", { pass = true })
		pen:beam({ 0, -0.1, 0.15 }, { 0, 0.95, 1.2 }, 0.18, 0.18, "dark", { pass = true })
		shine(pen, lantern(pen:at(0, -0.3, 1.5), 0.95), o, "Point", { brightness = 1.7, range = 18 })
	end,
}

Lamps.torch = {
	say = "A burning torch on a stake.", size = { 1.4, 7, 1.4 }, folder = "Lights", stem = 0.4, sink = 0.3, options = options({ high = "height (5.6)" }),
	make = function(pen: any, o: any)
		local high = o.high or 5.6
		pen:box(0.5, high, 0.5, 0, 0, 0, "wood")
		pen:pole(0.8, 1, 0, high - 0.3, 0, "dark")
		pen:at(0, high + 0.4, 0, 15):pyramid(0.95, 1.6, 0.95, 0, 0, 0, "glow", { pass = true, name = "Flame" })
		local heart = pen:ball(0.7, 0, high + 0.6, 0, "glow+", { pass = true, name = "Flame" })
		shine(pen, heart, o, "Point", { brightness = 2.4, range = 24 })
		pen:make("Fire", { Size = 3, Heat = 6 }, heart)
	end,
}

Lamps["ball-lamp"] = {
	say = "A toy street lamp: thick post, big shining ball.", size = { 3.4, 12, 3.4 }, folder = "Lights", stem = 0.9, options = options({ high = "height of the post (8.6)" }),
	make = function(pen: any, o: any)
		local high = o.high or 8.6
		pen:pole(1, 2.8, 0, 0, 0, "frame-")
		pen:pole(0.6, 2, 0, 1, 0, "white")
		pen:pole(high - 1.4, 1.3, 0, 1.4, 0, "frame")
		pen:pole(0.7, 1.9, 0, high, 0, "white")
		local ball = pen:ball(2.7, 0, high + 1.8, 0, "glow", { name = "Light", pass = true })
		pen:pole(0.5, 1.2, 0, high + 3, 0, "frame", { pass = true })
		shine(pen, ball, o, "Point", { brightness = 1.2, range = 20 })
	end,
}

Lamps["street-lamp"] = {
	say = "A modern street lamp with a long arm; the light falls down in a pool.", size = { 7, 18, 1.4 }, folder = "Lights", stem = 0.7, options = options({ high = "height (17)", look = "look of the light (window)", arm = "length of the arm (5)" }),
	make = function(pen: any, o: any)
		local high, arm = o.high or 17, o.arm or 5
		pen:pole(1.8, 2, 0, 0, 0, "dark")
		pen:pole(high - 1, 1, 0, 1, 0, "dark")
		pen:beam({ 0, high - 0.6, 0 }, { arm, high + 0.4, 0 }, 0.35, 0.45, "dark")
		pen:bar(2.4, 0.4, 1.1, arm, high + 0.35, 0, "dark")
		local lamp = pen:bar(2, 0.16, 0.8, arm, high + 0.08, 0, o.look or "window", { name = "Light", pass = true })
		shine(pen, lamp, o, "Spot", { brightness = 5, range = 30, angle = 118, face = "Bottom" })
		pen:box(0.9, 1.3, 0.75, 0, 4.4, 0, "dark")
	end,
}

Lamps["light-bar"] = {
	say = "A clean floor lamp: a white foot with a tall bar of light.", size = { 1.8, 8, 1.8 }, folder = "Lights", stem = 0.7, options = options({ high = "height (7)", look = "look of the light (glow)" }),
	make = function(pen: any, o: any)
		local high = o.high or 7
		pen:pole(0.5, 1.9, 0, 0, 0, "trim")
		pen:pole(0.3, 1.5, 0, 0.5, 0, "accent")
		pen:box(0.9, high, 0.5, 0, 0.7, -0.15, "wall")
		local bar = pen:box(0.45, high - 1, 0.3, 0, 1.2, 0.2, o.look or "flame", { name = "Light", pass = true })
		pen:box(1.1, 0.4, 0.8, 0, high + 0.7, 0, "trim")
		shine(pen, bar, o, "Point", { brightness = 0.9, range = 18 })
	end,
}

Lamps["ceiling-lamp"] = {
	say = "A lamp that hangs from a ceiling: give y, the height it hangs from.", size = { 3, 4, 3 }, folder = "Lights", pass = true, options = options({ cord = "length of the cord (2.4)", kind = "shade, lantern or bar (shade)" }),
	make = function(pen: any, o: any)
		local cord = o.cord or 2.4
		pen:box(0.14, cord, 0.14, 0, -cord, 0, "dark", { pass = true })
		local lamp
		if o.kind == "lantern" then
			lamp = lantern(pen:at(0, -cord - 1, 0), 1.1)
		elseif o.kind == "bar" then
			pen:bar(6.4, 0.3, 1.2, 0, -cord - 0.1, 0, "dark", { pass = true })
			lamp = pen:bar(6, 0.16, 0.8, 0, -cord - 0.3, 0, "glow", { name = "Light", pass = true })
		else
			pen:pole(0.5, 1.2, 0, -cord - 0.4, 0, "cloth", { pass = true })
			pen:pole(0.7, 2.6, 0, -cord - 1.05, 0, "cloth", { pass = true })
			lamp = pen:ball(0.95, 0, -cord - 1.15, 0, "glow", { name = "Light", pass = true })
		end
		shine(pen, lamp, o, "Point", { brightness = 1.3, range = 22 })
	end,
}

Lamps["string-lights"] = {
	say = "A cable with round bulbs between two points { x, y, z }.", size = { 20, 2, 1 }, folder = "Lights", line = true, air = true, pass = true,
	options = options({ from = "{ x, y, z }", to = "{ x, y, z }", sag = "how deep it hangs (2.4)", gap = "studs between bulbs (3)", look = "look of the bulbs (glow)", lanterns = "true: paper lanterns instead of bulbs" }),
	make = function(pen: any, o: any)
		local a, b = o.from or { -10, 12, 0 }, o.to or { 10, 12, 0 }
		local long = math.sqrt((b[1] - a[1]) ^ 2 + (b[2] - a[2]) ^ 2 + (b[3] - a[3]) ^ 2)
		local gap = o.gap or (if o.lanterns then 6 else 3)
		local n = math.max(3, math.floor(long / gap + 0.5))
		local points = pen:rope(a, b, o.sag or 2.4, n, 0.12, "dark")
		local look = o.look or "glow"
		for i = 2, n do
			local p = points[i]
			local bulb
			if o.lanterns then
				bulb = pen:egg(1.9, 2.2, 1.9, p[1], p[2] - 1.5, p[3], if i % 3 == 0 then "cloth" else look, { pass = true, name = "Lantern" })
				pen:pole(0.2, 1.1, p[1], p[2] - 0.55, p[3], "dark", { pass = true })
				pen:pole(0.2, 1, p[1], p[2] - 2.7, p[3], "dark", { pass = true })
				pen:at(p[1], p[2] - 2, p[3], math.deg(math.atan2(-(b[3] - a[3]), b[1] - a[1]))):shine(1.7, 6, if i % 3 == 0 then "cloth" else look, { both = true, clear = 0.93 })
			else
				bulb = pen:ball(0.55, p[1], p[2] - 0.31, p[3], look, { pass = true, name = "Bulb" })
			end
			-- one light for every third bulb is enough and cheap
			if i % 3 == 2 then
				shine(pen, bulb, o, "Point", { brightness = 1.1, range = 17 })
			end
		end
	end,
}

Lamps.candles = {
	say = "Three candles in a pool of wax.", size = { 2, 1.6, 2 }, folder = "Lights", free = true, pass = true, options = options(),
	make = function(pen: any, o: any)
		pen:pole(0.1, 1.8, 0, 0, 0, "paper", { pass = true })
		local first
		for i, h in { 1.1, 0.7, 0.45 } do
			local p = pen:at(0, 0, 0, i * 120)
			p:pole(h, 0.42, 0, 0, 0.45, "paper", { pass = true })
			local flame = p:egg(0.22, 0.42, 0.22, 0, h + 0.24, 0.45, "glow", { pass = true, name = "Flame" })
			first = first or flame
		end
		shine(pen, first, o, "Point", { brightness = 0.8, range = 10 })
	end,
}

Lamps.lantern = { hidden = true, make = lantern }
return Lamps

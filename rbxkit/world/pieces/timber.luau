--!strict
-- @part world/pieces/timber | timber houses with sagging tiled roofs: an inn, a house, a cottage, a chapel, a windmill; and their windows, doors, beams | needs world/pen, world/solid
--
-- Houses to look at, solid inside. For rooms with furniture take timber-house, cottage or shop (pieces/houses).
-- far = true gives the cheap copy of a house for the distance: long boards on the roof, plain windows, a quarter of the parts.

local roblox: any = require("@lune/roblox")
local Solid = require("../base/solid") :: any
local Color3 = roblox.Color3 :: any

local Timber: { [string]: any } = {}

local sin, cos, rad, pi, abs, min, max, floor, sqrt = math.sin, math.cos, math.rad, math.pi, math.abs, math.min, math.max, math.floor, math.sqrt
local PASS = { pass = true }

-- ----------------------------------------------------------------------------------------------- parts of houses

-- An iron lantern on a chain; the pen stands at the hook. o: drop (length of the chain), light = false, brightness, range
local function lantern(pen: any, o: any): any
	local drop = o.drop or 1.2
	for i = 0, floor(drop / 0.42) - 1 do
		pen:box(if i % 2 == 0 then 0.34 else 0.12, 0.5, if i % 2 == 0 then 0.12 else 0.34, 0, -0.46 - i * 0.42, 0, "dark+", PASS)
	end
	local p = pen:at(0, -drop, 0)
	p:pyramid(1.9, 0.9, 1.9, 0, -0.9, 0, "dark+", PASS)
	p:box(1.95, 0.18, 1.95, 0, -1.06, 0, "dark", PASS)
	local glass = p:box(1.1, 1.55, 1.1, 0, -2.6, 0, "glow", { pass = true, name = "Light" })
	for _, x in { -1, 1 } do
		for _, z in { -1, 1 } do
			p:box(0.2, 1.57, 0.2, x * 0.62, -2.61, z * 0.62, "dark", PASS)
		end
	end
	p:box(1.65, 0.28, 1.65, 0, -2.87, 0, "dark", PASS)
	if o.light ~= false then
		pen:light(glass, "Point", { color = o.color or "#FFB45A", brightness = o.brightness or 1.1, range = o.range or 20 })
	end
	return glass
end

-- A window on a wall; the pen stands at its foot on the outer face. o: lit, shutters, box (flowers)
local function window(pen: any, w: number, h: number, o: any)
	local random = pen.random
	local p = pen:at(0, 0, 0, 0, 0, random:number(-1.2, 1.2))
	if o.lit then -- brighter in the middle, darker curtains at the sides
		p:bar(w + 0.13, h * 1.05, 0.3, 0, h / 2, 0.02, "window", { name = "Window" })
		p:bar(w * 0.56, h * 0.7, 0.3, 0, h * 0.45, 0.05, "window+")
		for _, s in { -1, 1 } do
			p:bar(w * 0.2, h, 0.3, s * w * 0.4, h / 2, 0.08, "window-", { rz = s * 3 })
		end
	else
		p:bar(w + 0.13, h * 1.05, 0.3, 0, h / 2, 0.02, "pane", { name = "Window" })
		p:bar(w * 0.2, h * 1.02, 0.3, -w * 0.18, h / 2, 0.05, "pane+", { rz = -16 }) -- a streak of sky
	end
	for _, s in { -1, 1 } do
		p:box(0.55, h + 0.4, 0.75, s * (w / 2 + 0.15), -0.2, 0.2, "frame")
	end
	p:box(w + 1.4, 0.7, 0.95, 0, h - 0.1, 0.25, "frame", { rz = random:number(-1, 1) })
	p:box(w + 1.6, 0.45, 1.25, 0, -0.42, 0.33, "frame-")
	p:box(0.26, h, 0.5, 0, 0, 0.1, "frame")
	p:box(w, 0.26, 0.48, 0, h * 0.54, 0.1, "frame")
	if o.shutters then
		for _, s in { -1, 1 } do
			local q = p:at(s * (w / 2 + 0.45), 0, 0.3, s * -random:number(8, 26), 0, random:number(-1.6, 1.6))
			q:box(w * 0.5, h + 0.2, 0.28, s * w * 0.25, -0.1, 0, "shutter")
			q:beam({ s * w * 0.06, h * 0.14, 0.1 }, { s * w * 0.44, h * 0.86, 0.1 }, 0.34, 0.3, "shutter-", PASS)
		end
	end
	if o.box then
		p:box(w + 0.9, 0.95, 1.15, 0, -1.45, 0.9, "wood")
		for _, s in { -1, 1 } do
			p:form("clump", w * 0.62, 1.15, 1.35, s * w * 0.25, -0.2, 0.95, "leaf~", { ry = s * 50, pass = true, shape = 2 })
		end
		for i = 0, 3 do
			p:bar(0.44, 0.44, 0.44, (i - 1.5) * w * 0.27, 0.3 + (i % 2) * 0.16, 1.2 + (i % 2) * 0.12, "flower~", { rx = 45, ry = random:number(20, 60), pass = true })
		end
	end
end

-- A door of planks under a round arch of stones. w x h is the opening; the pen stands at the sill on the outer face.
local function door(pen: any, w: number, h: number, o: any)
	local random = pen.random
	local spring = h - w / 2
	pen:box(w, spring, 0.3, 0, 0, -0.02, "door-")
	for i = 0, 4 do
		local x = -w / 2 + (i + 0.5) * w / 5
		local top = spring + sqrt(max(0, (w / 2) ^ 2 - (abs(x) - w / 5 * 0.35) ^ 2))
		pen:box(w / 5 - 0.07, top, 0.4, x, 0, 0.1 + (i % 2) * 0.05, "door~", { name = "Door" })
	end
	for _, y in { h * 0.2, h * 0.62 } do
		pen:box(w * 0.86, 0.42, 0.62, -w * 0.05, y, 0.1, "dark+", PASS)
	end
	pen:dot(0.6, w * 0.3, h * 0.43, 0.5, "gold", { pass = true, name = "Handle" })
	local look, deep = o.look or "stone", 1.3
	for _, s in { -1, 1 } do
		local y, k = 0, 0
		while y < spring - 0.1 do
			local q = min(random:number(1.4, 2.1), spring - y)
			local wide = if k % 2 == 0 then 1.5 else 1.1
			pen:box(wide, q - 0.06, deep + random:number(0, 0.2), s * (w / 2 + wide / 2 - 0.05), y, 0.2, look .. "~")
			y += q
			k += 1
		end
	end
	for i = 0, 6 do
		local t = (i + 0.5) / 7 * pi
		local r = w / 2 + 0.68
		local key = i == 3
		pen:bar(r * pi / 7 * 1.06, if key then 1.9 else 1.45, deep + (if key then 0.35 else random:number(0.02, 0.15)), -cos(t) * r, spring + sin(t) * r, 0.2, look .. "~", { rz = 90 - math.deg(t) })
	end
end

-- Beams over plaster on one face; the pen stands at the foot of the storey on the outer face. free[i] = true: no brace in bay i
local function beams(pen: any, long: number, high: number, bays: number, free: { [number]: boolean })
	local random = pen.random
	local t = 0.95
	pen:box(long + 0.3, t, 0.6, 0, -0.05, 0.08, "frame")
	pen:box(long + 0.3, t, 0.6, 0, high - t + 0.05, 0.08, "frame")
	local bay = (long - t) / bays
	for i = 0, bays do
		local edge = i == 0 or i == bays
		pen:box(t, high, if edge then 0.76 else 0.55, -long / 2 + t / 2 + i * bay + (if i == 0 then -0.06 elseif edge then 0.06 else 0), 0, 0.1, "frame", { rz = if edge then 0 else random:number(-1.4, 1.4) })
	end
	for i = 1, bays do
		if not free[i] and bay > 3 then
			local x = -long / 2 + t / 2 + (i - 0.5) * bay
			local s = if x < 0 then 1 else -1
			pen:beam({ x - s * (bay / 2 - 0.4), 0.8, 0.06 }, { x + s * (bay / 2 - 0.4), high - 0.8, 0.06 }, 0.78, 0.42, "frame")
		end
	end
end

-- Corner stones, and n single stones that look out of the wall away from the holes (their x).
local function corners(pen: any, long: number, high: number, n: number, holes: { number })
	local random = pen.random
	for _, s in { -1, 1 } do
		local y, k = 0, 0
		while y < high - 0.4 do
			local h = min(random:number(1.7, 2.5), high - y)
			local w = if k % 2 == 0 then 2.7 else 1.7
			pen:box(w, h - 0.09, 0.7, s * (long / 2 - w / 2 + 0.25), y, 0.05, "stone~")
			y += h
			k += 1
		end
	end
	for _ = 1, n do
		local x, y = random:number(-long / 2 + 3.6, long / 2 - 3.6), random:number(0.6, high - 2.4)
		local ok = true
		for _, hole in holes do
			ok = ok and abs(x - hole) >= 4.4
		end
		if ok then
			local w = random:number(1.7, 2.6)
			pen:box(w, 1.05, random:number(0.46, 0.58), x, y, 0, "stone~", PASS)
			if random:chance(0.5) then
				pen:box(w * 0.7, 0.95, random:number(0.36, 0.44), x + w * 0.35, y + 1.12, 0, "stone~", PASS)
			end
		end
	end
end

-- A chimney, a little crooked, with a pot and thin smoke. o: far, smoke = false
local function chimney(pen: any, high: number, w: number, o: any)
	local random = pen.random
	pen:box(w + 1, 1.2, w + 1, 0, -0.4, 0, "base")
	for i = 1, 2 do
		pen:box(w - i * 0.15, high / 2 + 0.1, w - i * 0.15, random:number(-0.03, 0.03), (i - 1) * high / 2, 0, "stone~", { ry = random:number(-3, 3) })
	end
	for i = 1, if o.far then 0 else 3 do
		pen:box(1.4, 0.85, w + 0.14, random:number(-0.45, 0.45), high * i / 4 + random:number(-0.4, 0.4), 0, "base~", PASS)
	end
	pen:box(w + 0.9, 0.9, w + 0.9, 0, high, 0, "base", { ry = 3 })
	local pot = pen:pole(1.9, 1.5, 0, high + 0.8, 0, "roof-", PASS)
	if o.smoke ~= false then
		pen:make("Smoke", { Color = Color3.fromRGB(214, 206, 206), Opacity = 0.07, RiseVelocity = 4, Size = 1.6 }, pot)
	end
end

-- A carved board with its middle at the pen: a frame, painted letters on one side or both.
local function board(pen: any, words: string, w: number, h: number, o: any)
	local b = pen:bar(w, h, 0.45, 0, 0, 0, "board", { name = "Sign" })
	for _, s in { -1, 1 } do
		pen:bar(w + 0.7, 0.42, 0.8, 0, s * (h / 2 + 0.12), 0, "frame+")
		pen:bar(0.42, h + 0.1, 0.76, s * (w / 2 + 0.1), 0, 0, "frame+")
	end
	for _, face in if o.both then { "Back", "Front" } else { "Back" } do
		pen:text(b, face, words, { font = o.font, wide = o.wide or 0.84, high = o.high or 0.82 })
	end
end

Timber.parts = { hidden = true, lantern = lantern, window = window, door = door, beams = beams, corners = corners, chimney = chimney, board = board }

-- ----------------------------------------------------------------------------------------------- the house

Timber["gable-house"] = {
	say = "A house with its gable to the street: stone below, timber above that juts out, a sagging tiled roof.", folder = "Buildings", flat = 10, lazy = 4,
	size = { 29, 40, 34 },
	options = {
		w = "width of the ground floor (21)", d = "its depth (26)", stone = "height of the ground floor (9.6)", upper = "height of the timber floor (9)", jut = "how far that juts out (1.4)", rise = "height of the roof (15)",
		door = "x of the door from the middle", window = "x of the window beside it", glow = "share of lit windows (0.6)", box = "true: flowers at a window", shutters = "true: shutters below", dormer = "1 or -1: a dormer to that side",
		chimney = "1, -1 or false", far = "true: the cheap copy for the distance", text = "words on a sign over the door",
	},
	make = function(given: any, o: any)
		local random = given.random
		local w, d, h1, h2, jut, rise, far = o.w or 21, o.d or 26, o.stone or 9.6, o.upper or 9, o.jut or 1.4, o.rise or 15, o.far == true
		local function lit(): boolean
			return random:chance(o.glow or 0.6)
		end
		local pen = if random:chance(0.4) then given:dressed({ wall = "wall2" }) else given
		pen:box(w + 1.6, 3.4, d + 1.6, 0, -2.4, 0, "base")
		pen:box(w, h1 + 1, d, 0, 0, 0, if far then "wall" else "stone")
		local dx, wx = o.door or -w * 0.2, o.window or w * 0.22
		local front, back, left, right = pen:at(0, 1, d / 2), pen:at(0, 1, -d / 2, 180), pen:at(-w / 2, 1, 0, -90), pen:at(w / 2, 1, 0, 90)
		if far then
			front:box(4.6, 7, 0.5, dx, 0, 0, "door")
			front:box(6, 1, 0.8, dx, 7, 0, "stone~")
			for _, s in { -1, 1 } do
				front:box(1, 7, 0.8, dx + s * 2.7, 0, 0, "stone~")
			end
			front:box(3.6, 3.6, 0.4, wx, 2.6, 0, if lit() then "window" else "pane")
			front:box(5, 0.6, 0.8, wx, 2, 0, "frame")
			front:box(5, 0.6, 0.8, wx, 6.2, 0, "frame")
		else
			corners(front, w, h1, 5, { dx, wx })
			corners(left, d, h1, 3, { d * 0.18 })
			corners(right, d, h1, 3, { -d * 0.18 })
			corners(back, w, h1, 0, {})
			door(front:at(dx, 0, 0.1), 5, 8, {})
			for i = 0, 1 do
				pen:box(7.4 + i * 1.6, 0.95 - i * 0.45, 2 + i * 1.6, dx, 0, d / 2 + 1.4 + i * 0.6, "stone~", { ry = random:number(-2, 2) })
			end
			window(front:at(wx, 2.9, 0.1), 4.4, 4, { lit = true, box = true, shutters = o.shutters })
			window(left:at(d * 0.18, 3, 0.1), 3.6, 3.6, { lit = lit(), shutters = o.shutters })
			window(right:at(-d * 0.18, 3, 0.1), 3.6, 3.6, { lit = lit(), shutters = o.shutters })
		end
		-- the upper floor juts out over beam ends and bent brackets
		local y = h1 + 1
		local w2, d2 = w + jut * 2, d + jut * 2
		pen:box(w2 + 0.4, 1.1, d2 + 0.4, 0, y, 0, "frame")
		if not far then
			for i = 0, 4 do
				pen:box(0.95, 0.95, jut + 1.2, -w2 / 2 + 1.2 + i * (w2 - 2.4) / 4, y - 0.9, d2 / 2 - 0.4, "frame-", PASS)
			end
			for _, x in { -w / 2 + 0.7, w / 2 - 0.7 } do
				Solid.bent(pen, { x, y - 4, d / 2 + 0.3 }, { x, y - 0.6, d2 / 2 - 0.1 }, 0.35, { 0, -0.6, 0.6 }, 0.85, 0.85, "frame-")
			end
		end
		y += 1
		pen:box(w2, h2, d2, 0, y, 0, "wall")
		local uf, ub, ul, ur = pen:at(0, y, d2 / 2), pen:at(0, y, -d2 / 2, 180), pen:at(-w2 / 2, y, 0, -90), pen:at(w2 / 2, y, 0, 90)
		if far then
			for i, face in { uf, ul, ur } do
				beams(face, if i == 1 then w2 else d2, h2, 3, { [2] = true })
				face:box(3.4, 3.8, 0.4, 0, 2.2, 0, if lit() then "window" else "pane")
				face:box(4.6, 0.6, 0.8, 0, 1.6, 0, "frame")
				face:box(0.4, 3.8, 0.6, 0, 2.2, 0, "frame")
			end
		else
			local two = { [2] = true, [4] = true }
			beams(uf, w2, h2, 5, two)
			beams(ub, w2, h2, 2, {})
			beams(ul, d2, h2, 5, two)
			beams(ur, d2, h2, 5, two)
			local bay = (w2 - 0.95) / 5
			window(uf:at(-bay, 2.6, 0.1), 3.1, 4, { lit = lit(), box = o.box })
			window(uf:at(bay, 2.6, 0.1), 3.1, 4, { lit = lit() })
			local side = (d2 - 0.95) / 5
			for _, face in { ul, ur } do
				window(face:at(-side, 2.6, 0.1), 3.3, 4, { lit = lit() })
				window(face:at(side, 2.6, 0.1), 3.3, 4, { lit = lit() })
			end
			if o.text then
				board(uf:at(0, -0.1, 1, 0, 0, -1), o.text, min(w * 0.6, 12), 2.5, {})
			end
		end
		y += h2
		Solid.tiles(pen:at(0, y, 0, 90), d2, w2, { rise = rise, over = 2.8, side = 2, sag = 1.3, rows = 7, tile = 5.4, collar = 0.56, far = far })
		if not far then
			window(pen:at(0, y + 2, d2 / 2 + 0.05), 3, 4, { lit = lit() })
		end
		if o.dormer and not far then
			local q = pen:at(o.dormer * w2 * 0.2, y + rise * 0.2, d2 * 0.06, o.dormer * 90)
			q:box(5.4, 6.2, 9, 0, 0, 0.6, "wall")
			q:box(0.8, 6.2, 0.8, -2.6, 0, 4.9, "frame")
			q:box(0.8, 6.2, 0.8, 2.6, 0, 4.9, "frame")
			window(q:at(0, 1.4, 5.1), 2.8, 3.4, { lit = lit() })
			Solid.tiles(q:at(0, 6.1, 0.8, 90), 8.6, 5.6, { rise = 4.4, over = 1.2, side = 1.1, sag = 0.3, rows = 3, tile = 3, frame = false, rafters = false, boards = 2, caps = 2, one = -1, slices = 2 })
		end
		if o.chimney ~= false then
			chimney(pen:at((o.chimney or 1) * w2 * 0.27, y + rise * 0.28, -d2 * 0.24), rise * 0.95, 3, { far = far })
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- the cottage

Timber["porch-cottage"] = {
	say = "A low cottage with its eaves to the street and one gable over a round door.", size = { 25, 29, 28 }, folder = "Buildings", flat = 8, lazy = 4,
	options = { w = "width (20)", d = "depth (16)", rise = "height of the roof (12.5)", chimney = "false for none" },
	make = function(pen: any, o: any)
		local w, d, h = o.w or 20, o.d or 16, 10
		pen:box(w + 1.4, 3.2, d + 1.4, 0, -2, 0, "base")
		pen:box(w, h, d, 0, 1, 0, "wall")
		local front, back, left, right = pen:at(0, 1.2, d / 2), pen:at(0, 1.2, -d / 2, 180), pen:at(-w / 2, 1.2, 0, -90), pen:at(w / 2, 1.2, 0, 90)
		beams(front, w, h, 3, { true, true, true })
		beams(left, d, h, 3, { [2] = true })
		beams(right, d, h, 3, { [2] = true })
		beams(back, w, h, 3, {})
		window(left:at(0, 3, 0.1), 4.2, 4, { lit = true, shutters = true })
		window(right:at(0, 3, 0.1), 4.2, 4, { shutters = true })
		window(front:at(w * 0.32, 3, 0.1), 3.6, 4, { lit = true, box = true })
		Solid.tiles(pen:at(0, h + 1, 0), w, d, { rise = o.rise or 12.5, over = 3.2, side = 2, sag = 1.4, rows = 6, tile = 5.4 })
		local porch = pen:at(-w * 0.16, 0, d / 2 + 1.6)
		porch:box(9.4, 11.6, 5, 0, 0, 0, "wall")
		porch:box(10.2, 3, 5.8, 0, -1.85, 0, "base")
		local face = porch:at(0, 1.2, 2.5)
		beams(face, 9.4, 10.4, 1, { true })
		door(face:at(0, 0, 0.1), 4.8, 8, {})
		porch:box(8, 0.9, 2.6, 0, 0, 4.2, "stone~", { ry = 2 })
		Solid.tiles(porch:at(0, 11.6, -2.2, 90), 9.6, 9.4, { rise = 8.6, over = 1.9, side = 1.5, sag = 0.5, rows = 5, tile = 3.2, collar = 0.5, one = -1, boards = 3, caps = 3, rafters = false })
		local eye = porch:at(0, 15.4, 2.75) -- a round window with a cross
		for i = 0, 3 do
			eye:bar(3.1, 1.28, 0.5 + i * 0.02, 0, 0, 0, "frame", { rz = i * 45 })
		end
		for i = 0, 2 do
			eye:bar(2.1, 1.2, 0.6 + i * 0.04, 0, 0, 0.02, "window", { rz = i * 60 })
		end
		eye:bar(0.24, 2.3, 0.84, 0, 0, 0, "frame")
		eye:bar(2.3, 0.24, 0.8, 0, 0, 0, "frame")
		if o.chimney ~= false then
			chimney(pen:at(w * 0.3, h + 3, -d * 0.16), 13, 2.8, {})
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- the inn

-- A hand forged nail, square and tapered, bent by a bad blow. It grows to +y and leans over to +x; the head sits at the end.
local function nail(pen: any, long: number, thick: number)
	local n, x, y, bend = 9, 0, -2, 0
	local step = (long + 2) / n
	for i = 1, n do
		local t = i / n
		bend = 74 * max(0, min(1, (t - 0.46) / 0.26))
		local nx, ny = x + sin(rad(bend)) * step, y + cos(rad(bend)) * step
		local w = thick * (0.6 + 0.42 * t)
		pen:beam({ x, y, 0 }, { nx, ny, 0 }, w, w, "dark+", { more = 0.34, name = "Nail" })
		x, y = nx, ny
	end
	local h = pen:at(x, y, 0, 0, 0, -bend)
	h:box(thick * 2.5, thick * 0.6, thick * 2.5, 0, -0.1, 0, "dark++", { name = "Nail" })
	h:pyramid(thick * 2.5, thick * 0.6, thick * 2.5, 0, thick * 0.5, 0, "dark++", { name = "Nail" })
end

Timber.inn = {
	say = "A broad inn with a cross gable on posts, an open porch with lanterns, a terrace and its name on two signs.", size = { 41, 51, 42 }, folder = "Buildings", flat = 12, lazy = 4,
	options = { text = "the name on the signs", nail = "true: one giant bent nail through the roof", light = "false: lanterns without light" },
	make = function(pen: any, o: any)
		local random = pen.random
		local words = o.text or pen.style.names[1]
		local W, D, H1, H2 = 33, 24, 10, 9.4
		local b = pen:at(0, 0, -5)
		b:box(W + 1.8, 3.6, D + 1.8, 0, -2.4, 0, "base")
		b:box(W, H1 + 1, D, 0, 0, 0, "stone")
		local front, back, left, right = b:at(0, 1, D / 2), b:at(0, 1, -D / 2, 180), b:at(-W / 2, 1, 0, -90), b:at(W / 2, 1, 0, 90)
		corners(left, D, H1, 5, { -5, 5 })
		corners(right, D, H1, 3, { 0 })
		corners(back, W, H1, 0, {})
		corners(front, W, H1, 0, {})
		window(left:at(-5.6, 2.2, 0.1), 4.4, 4.2, { lit = true, shutters = true })
		window(left:at(5.6, 2.2, 0.1), 4.4, 4.2, { shutters = true })
		window(right:at(0, 3, 0.1), 4.4, 4.4, { lit = true, shutters = true })
		window(front:at(11.2, 3, 0.1), 5, 4.6, { lit = true })
		window(front:at(-10, 3, 0.1), 5, 4.6, { lit = true })
		door(front:at(2, 0, 0.1), 5.8, 8.8, {})
		local y, jut = H1 + 1, 1.3
		local w2, d2 = W + jut * 2, D + jut * 2
		b:box(w2 + 0.4, 1.1, d2 + 0.4, 0, y, 0, "frame")
		for i = 0, 6 do
			b:box(0.95, 0.95, 2.4, -w2 / 2 + 1.2 + i * (w2 - 2.4) / 6, y - 0.9, d2 / 2 - 0.4, "frame-", PASS)
		end
		for i = 0, 4 do
			b:box(2.4, 0.93, 0.95, -w2 / 2 + 0.4, y - 0.88, -d2 / 2 + 1.2 + i * (d2 - 2.4) / 4, "frame-", PASS)
		end
		y += 1
		b:box(w2, H2, d2, 0, y, 0, "wall")
		local uf, ub, ul, ur = b:at(0, y, d2 / 2), b:at(0, y, -d2 / 2, 180), b:at(-w2 / 2, y, 0, -90), b:at(w2 / 2, y, 0, 90)
		beams(uf, w2, H2, 7, { [5] = true, [1] = true, [2] = true, [3] = true })
		beams(ub, w2, H2, 5, {})
		beams(ul, d2, H2, 5, { [2] = true, [4] = true })
		beams(ur, d2, H2, 5, { [3] = true })
		local side, bay = (d2 - 0.95) / 5, (w2 - 0.95) / 7
		window(ul:at(-side, 2.8, 0.1), 3.4, 4.2, { lit = true, box = true })
		window(ul:at(side, 2.8, 0.1), 3.4, 4.2, { box = true })
		window(ur:at(0, 2.8, 0.1), 3.4, 4.2, { lit = true })
		window(uf:at(bay, 2.8, 0.1), 3.2, 4.2, { lit = true, box = true })
		y += H2
		Solid.tiles(b:at(0, y, 0), w2, d2, { rise = 15.5, over = 3, side = 2.2, sag = 2, rows = 7, tile = 6 })
		window(b:at(-w2 / 2 - 0.05, y + 2.4, 0, -90), 3.2, 4.2, { lit = true })
		if o.nail then
			nail(b:at(4.5, y + 14.6, 0, -84, 0, 7), 16, 2.5)
		end
		-- the cross gable comes forward on the left; below it is open
		local gw, gd, gy = 14, 10, 11
		local g = pen:at(-9.6, 0, 11)
		for _, x in { -1, 1 } do
			g:box(2.4, 2.2, 2.4, x * (gw / 2 - 1), -0.6, gd / 2 - 1.4, "base", { ry = x * 4 })
			g:box(1.4, 10, 1.4, x * (gw / 2 - 1), 1.4, gd / 2 - 1.4, "frame", { ry = x * 3 })
			Solid.bent(g, { x * (gw / 2 - 1.4), 7.4, gd / 2 - 1.4 }, { x * (gw / 2 - 5), 11, gd / 2 - 1.4 }, 0.6, { x * 0.7, 0.7, 0 }, 1, 0.95, "frame-")
		end
		g:box(gw + 0.4, 1.15, gd + 2, 0, gy, 0.05, "frame")
		g:box(gw, H2 + 2, gd + 2, 0, gy + 1, 0, "wall")
		local gf = g:at(0, gy + 1, gd / 2 + 1)
		beams(gf, gw, H2 + 2, 3, { [2] = true })
		beams(g:at(-gw / 2, gy + 1, 0.4, -90), gd + 1, H2 + 2, 2, { [1] = true })
		beams(g:at(gw / 2, gy + 1, 0.4, 90), gd + 1, H2 + 2, 2, {})
		window(gf:at(0, 3, 0.1), 3.8, 5, { lit = true, box = true })
		Solid.tiles(g:at(0, gy + H2 + 3, -6, 90), gd + 12, gw, { rise = 12.6, over = 2.4, side = 1.9, sag = 1, rows = 6, tile = 5.6, collar = 0.6, one = -1 })
		-- a roof over the door
		local porch = pen:at(6.6, 11.6, 7.2)
		local plane = porch:at(0, 0, 0, 0, 24)
		for i = 0, 3 do
			local x = -9
			while x < 9.4 do
				local w = random:number(2.6, 4)
				if 9.6 - x < 4.4 then
					w = 9.6 - x
				end
				plane:bar(w - 0.05, 0.45, 2.4, x + w / 2, 0.1 + random:number(0, 0.12), 0.9 + i * 1.85, "roof~", { rx = -5, name = "Roof" })
				x += w
			end
		end
		for _, x in { -8.2, 0.4, 8.6 } do
			porch:box(1.05, 9.6, 1.05, x, -12.6, 6, "frame", { ry = 4 })
		end
		porch:box(19, 1, 1.02, 0.2, -3.4, 6, "frame")
		for i = 0, 6 do -- the terrace
			pen:box(2.7, 0.9, 8.4 + random:number(-0.3, 0.3), -1.2 + i * 2.76, 0, 11, "plank~", { ry = random:number(-0.7, 0.7) })
		end
		chimney(b:at(W / 2 - 3, y + 4, -3), 17, 3.8, {})
		lantern(porch:at(-4, -3.4, 6, 8), { range = 22, brightness = 1.2, drop = 0.7, light = o.light })
		lantern(g:at(0, gy, gd / 2 - 1.4), { range = 18, brightness = 1, drop = 0.8, light = o.light })
		-- the name over the porch, and once more on the side that looks down the road
		board(g:at(0, 11.9, gd / 2 + 1.75, 0, 0, -1.4), words, 12.6, 2.9, {})
		board(pen:at(-w2 / 2 - 1.15, 10.2, -5, -90, 0, 1), words, 14, 2.7, {})
	end,
}

-- ----------------------------------------------------------------------------------------------- chapel and mill

Timber.chapel = {
	say = "A small chapel: a square tower with an open bell room under a pointed roof, and a low nave.", size = { 24, 60, 39 }, folder = "Buildings", flat = 8, options = {},
	make = function(pen: any)
		pen:box(17, 14, 22, 0, -3, -8, "wall")
		pen:box(18.2, 4, 23.2, 0, -3.05, -8, "base")
		Solid.tiles(pen:at(0, 11, -8, 90), 22, 17, { rise = 13, over = 2, side = 1.4, sag = 0.8, far = true })
		for _, s in { -1, 1 } do
			for i = 0, 1 do
				local p = pen:at(s * 8.55, 2, -4 - i * 9, s * 90)
				p:box(2.4, 5.6, 0.4, 0, 0, 0, if i == 0 then "window" else "pane")
				p:box(3.4, 0.6, 0.8, 0, -0.5, 0, "stone~")
				p:box(3.4, 0.6, 0.8, 0, 5.4, 0, "stone~")
			end
		end
		local t = pen:at(0, 0, 7)
		t:box(11, 32, 11, 0, -3, 0, "stone")
		t:box(12.4, 4, 12.4, 0, -3.1, 0, "base")
		t:box(12, 1, 12, 0, 16, 0, "base")
		t:box(12.2, 1.2, 12.2, 0, 28.6, 0, "base")
		t:box(4.4, 7, 0.6, 0, 1, 5.5, "door")
		t:box(6, 1, 1, 0, 8, 5.5, "stone~")
		for _, x in { -1, 1 } do
			for _, z in { -1, 1 } do
				t:box(2, 8, 2, x * 4.6, 29.6, z * 4.6, "stone~")
			end
		end
		t:pole(0.7, 4.2, 0, 30.4, 0, "gold-")
		t:pole(1.6, 3.4, 0, 31, 0, "gold")
		t:egg(3, 2.6, 3, 0, 32.8, 0, "gold", { name = "Bell" })
		t:box(9, 0.8, 0.8, 0, 35, 0, "frame")
		t:box(12.6, 1, 12.6, 0, 37.4, 0, "base")
		Solid.lathe(t:at(0, 38, 0, 45), { { 11, -0.6 }, { 6.6, 4 }, { 3, 12 }, { 0, 21 } }, 4, { "roof-", "roof", "roof" }, 0.5)
		t:dot(1.2, 0, 59, 0, "gold", PASS)
		for i = 0, 1 do
			t:box(1.6, 4, 0.5, 0, 11 + i * 9, 5.5, if i == 0 then "window" else "pane")
		end
	end,
}

Timber["tower-mill"] = {
	say = "A round windmill of plaster on a stone foot, with a tiled cap and four sails.", size = { 36, 47, 22 }, folder = "Buildings", flat = 8, options = { turn_sails = "degrees the sails are turned (17)" },
	make = function(pen: any, o: any)
		Solid.lathe(pen, { { 9.4, -3 }, { 8.8, 6 } }, 8, "stone", 0.8)
		Solid.lathe(pen, { { 8.6, 6 }, { 6.4, 26 } }, 8, "wall", 0.8)
		Solid.drum(pen, 9.6, 1, 0, 5.6, 0, "frame", 8)
		Solid.drum(pen, 7.6, 1, 0, 25.6, 0, "frame", 8)
		Solid.lathe(pen, { { 9, 26 }, { 6, 30 }, { 2.6, 36 }, { 0, 39 } }, 8, { "roof-", "roof", "roof" }, 0.5)
		pen:box(4.4, 7, 0.6, 0, 0, 8.4, "door")
		pen:box(3, 3.4, 0.6, 0, 14, 7.4, "window")
		pen:box(4.2, 0.6, 1, 0, 13.4, 7.5, "frame")
		local hub = pen:at(0, 28.6, 9.4, 0, -6)
		hub:bar(1.6, 1.6, 7, 0, 0, -2, "frame")
		hub:bar(2.4, 2.4, 1.2, 0, 0, 1.4, "frame-")
		for i = 0, 3 do
			local s = hub:at(0, 0, 1.4 + i * 0.03, 0, 0, i * 90 + (o.turn_sails or 17))
			s:box(0.7, 18, 0.6, 0, 0, 0, "frame", { name = "Sail" })
			s:box(4.4, 13.4, 0.2, 2.4, 4, 0.1, "cloth2", { name = "Sail" })
			for k = 0, 3 do
				s:box(4.8, 0.4, 0.45, 2.4, 4 + k * 4.4, 0, "frame", { name = "Sail" })
			end
			s:box(0.4, 13.6, 0.5, 4.6, 4, 0, "frame", { name = "Sail" })
		end
	end,
}

return Timber

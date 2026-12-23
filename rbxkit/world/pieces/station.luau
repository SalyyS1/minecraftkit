--!strict
-- @part world/pieces/station | rooms, corridors, doors, desks, a reactor and a shuttle for a space station | needs world/pen
--
-- Rooms are closed shells with walls 1.2 thick, 14 to 26 high inside, so the camera of a player fits and no sun leaks in.
-- The pen stands in the middle of the floor (its top is 0). doors and windows name sides: front (+z), back, left (-x), right.
-- An opening is 12 wide and 11 high: two players pass each other. A corridor of the same width fits against it.

local Station: { [string]: any } = {}

local SIDES = { front = 0, right = 90, back = 180, left = -90 }

local function has(list: any, side: string): any
	if type(list) == "string" then
		return list == side or list == "all"
	end
	for _, one in list or {} do
		if one == side then
			return true
		elseif type(one) == "table" and one[1] == side then
			return one
		end
	end
	return false
end

-- One side of a room: panels of about 8 studs between ribs. The pen stands at the foot of the wall inside and looks
-- INTO the room (+z). open = { x0, x1, height }, glass = true for a long window.
local function side(pen: any, long: number, high: number, open: { number }?, glass: boolean?, seed: number)
	local bays = math.max(1, math.floor(long / 8 + 0.5))
	local bay = long / bays
	local function shell(x0: number, x1: number, y0: number, y1: number, look: string)
		if x1 - x0 > 0.05 and y1 - y0 > 0.05 then
			pen:box(x1 - x0, y1 - y0, 1.2, (x0 + x1) / 2, y0, -0.6, look, { name = "Wall" })
		end
	end
	local function piece(x0: number, x1: number)
		if glass then
			shell(x0, x1, 0, 3, "wall2")
			shell(x0, x1, high - 3, high, "wall")
			pen:box(x1 - x0, high - 6, 0.4, (x0 + x1) / 2, 3, -0.6, "glass", { name = "Glass" })
		else
			shell(x0, x1, 0, 4.4, "wall2")
			shell(x0, x1, 4.4, high, "wall")
			pen:box(x1 - x0, 0.45, 0.3, (x0 + x1) / 2, 4.3, 0.1, if seed % 2 == 0 then "accent" else "accent2", { name = "Stripe" })
		end
		pen:box(x1 - x0, 0.8, 0.5, (x0 + x1) / 2, 0, 0.2, "trim", { name = "Foot" })
		pen:box(x1 - x0, 0.9, 0.7, (x0 + x1) / 2, high - 0.9, 0.3, "trim")
	end
	if open then
		piece(-long / 2, open[1])
		piece(open[2], long / 2)
		shell(open[1], open[2], open[3], high, "wall")
		pen:box(open[2] - open[1], 0.9, 0.7, (open[1] + open[2]) / 2, high - 0.9, 0.3, "trim")
		-- the frame of the opening, with cut corners
		for _, s in { -1, 1 } do
			local x = if s < 0 then open[1] else open[2]
			pen:box(1, open[3], 2.2, x - s * 0.3, 0, -0.5, "trim")
			pen:bar(2.6, 0.9, 2.1, x - s * 1.4, open[3] - 0.9, -0.5, "trim", { rz = s * 45, pass = true })
		end
		pen:box(open[2] - open[1] + 1, 0.9, 2.2, (open[1] + open[2]) / 2, open[3] - 0.1, -0.5, "trim")
		pen:box(open[2] - open[1] - 3, 0.24, 0.24, (open[1] + open[2]) / 2, open[3] + 0.94, 0.5, "glow", { name = "Light", pass = true })
	else
		piece(-long / 2, long / 2)
	end
	for i = 0, bays do
		local x = -long / 2 + i * bay
		if not (open and x > open[1] - 0.6 and x < open[2] + 0.6) then
			pen:box(0.9, high, 0.8, math.clamp(x, -long / 2 + 0.45, long / 2 - 0.45), 0, 0.3, "trim")
		end
	end
end

-- Tells the world that people walk here: pieces that are put later find this floor by themselves.
local function walkable(pen: any, w: any, W: number, D: number)
	if w and w.decks then
		local x, y, z = pen:point(0, 0, 0)
		local fx, _, fz = pen:point(0, 0, 1)
		local hw, hd = W / 2 * pen.k, D / 2 * pen.k
		table.insert(w.decks, { x = x, z = z, y = y, hw = hw, hd = hd, turn = math.deg(math.atan2(fx - x, fz - z)), far = hw * hw + hd * hd + 1, room = true })
	end
end

local function room(pen: any, W: number, D: number, H: number, o: any)
	local random = pen.random
	local tile = o.tile or 8
	pen:box(W + 2.4, 1.2, D + 2.4, 0, -1.6, 0, "trim", { name = "Hull" })
	for _, x in { -1, 1 } do -- the corners of the shell
		for _, z in { -1, 1 } do
			pen:box(1.4, H + 0.4, 1.4, x * (W / 2 + 0.62), -0.4, z * (D / 2 + 0.62), "trim")
		end
	end
	local nx, nz = math.max(1, math.floor(W / tile + 0.5)), math.max(1, math.floor(D / tile + 0.5))
	for i = 1, nx do
		for k = 1, nz do
			local look = if (i + k) % 7 == 0 then "path" elseif random:chance(0.1) then "floor-" else "floor"
			pen:box(W / nx - 0.16, 0.4, D / nz - 0.16, -W / 2 + (i - 0.5) * W / nx, -0.4, -D / 2 + (k - 0.5) * D / nz, look, { name = "Floor" })
		end
	end
	for i, name in { "front", "right", "back", "left" } do
		local turn = SIDES[name]
		local wide = if name == "front" or name == "back" then W else D
		local far = if name == "front" or name == "back" then D / 2 else W / 2
		local p = pen:at(0, 0, 0, turn):at(0, 0, far, 180)
		local open = has(o.doors, name)
		local hole = nil
		if open then
			local at = if type(open) == "table" then open.at or 0 else 0
			hole = { at - 6, at + 6, math.min(11, H - 2) }
		end
		side(p, wide, H, hole, has(o.windows, name) and true or false, i)
	end
	if o.ceiling == "glass" then
		-- a roof of glass between beams: the stars belong to the room
		for i = 0, 1 do
			pen:box(W + 2.4, 1.4, 1.4, 0, H, (i - 0.5) * (D + 1.2), "trim", { name = "Beam" })
			pen:box(1.4, 1.4, D + 2.4, (i - 0.5) * (W + 1.2), H, 0, "trim", { name = "Beam" })
		end
		local bx, bz = math.max(2, math.floor(W / 14 + 0.5)), math.max(2, math.floor(D / 14 + 0.5))
		for i = 1, bx - 1 do
			pen:box(0.9, 1.2, D + 1, -W / 2 + i * W / bx, H + 0.05, 0, "trim", { name = "Beam" })
		end
		for i = 1, bz - 1 do
			pen:box(W + 1, 1, 0.9, 0, H + 0.12, -D / 2 + i * D / bz, "trim", { name = "Beam" })
		end
		pen:box(W + 0.6, 0.3, D + 0.6, 0, H + 0.5, 0, "glass", { name = "Glass", Transparency = 0.82, CastShadow = false })
		-- lamps along the upper edge, one light in the middle of each side
		for i, name in { "front", "right", "back", "left" } do
			local wide = if i % 2 == 1 then W else D
			local far = if i % 2 == 1 then D / 2 else W / 2
			local p = pen:at(0, 0, 0, SIDES[name]):at(0, 0, far, 180)
			local lamp = p:box(wide - 8, 0.3, 0.5, 0, H - 1.2, 0.8, o.glow or "glow", { name = "Light", pass = true })
			pen:light(lamp, "Surface", { brightness = o.light or 0.8, range = math.min(H + 16, 44), angle = 150, face = "Bottom" })
		end
	elseif o.ceiling ~= false then
		pen:box(W + 2.4, 1.2, D + 2.4, 0, H, 0, "ceiling", { name = "Ceiling" })
		-- light panels, a light in every second one
		local lx, lz = math.max(1, math.floor(W / 16 + 0.5)), math.max(1, math.floor(D / 16 + 0.5))
		local n = 0
		for i = 1, lx do
			for k = 1, lz do
				n += 1
				local x, z = -W / 2 + (i - 0.5) * W / lx, -D / 2 + (k - 0.5) * D / lz
				pen:box(7, 0.4, 2.6, x, H - 0.35, z, "trim", { name = "Lamp", pass = true })
				local lamp = pen:box(6.2, 0.2, 1.8, x, H - 0.5, z, o.glow or "glow", { name = "Light", pass = true })
				if n % 2 == 1 or lx * lz < 4 then
					pen:light(lamp, "Surface", { brightness = o.light or 0.8, range = math.min(H + 12, 40), angle = 140, face = "Bottom" })
				end
			end
		end
	end
end

local ROOM = {
	w = "width inside (40)", d = "depth inside (32)", h = "height inside (16)", doors = 'sides with an opening: { "front", "left" } or { { "front", at = 8 } }', windows = "sides with a long window to the stars",
	ceiling = '"glass": a roof of glass, false: open above', light = "brightness of the lamps (1.4)", glow = "look of the lamps (glow; danger for an alarm)", tile = "size of a floor plate (8)",
}

Station.hall = {
	say = "A large room of a station: plates, ribs, stripes, light panels, openings and windows where you say.", size = { 42, 18, 34 }, folder = "Buildings", flat = 4, options = ROOM,
	rise = 0.16, floor = true,
	make = function(pen: any, o: any, w: any)
		room(pen, o.w or 40, o.d or 32, o.h or 16, o)
		walkable(pen, w, o.w or 40, o.d or 32)
	end,
}

Station.corridor = {
	say = "A corridor along z with slanted upper corners, ribs, a light line and windows on one side.", size = { 14, 15, 34 }, folder = "Buildings", flat = 4,
	options = { long = "length (32)", w = "width inside (12)", h = "height inside (13)", windows = '"left", "right" or "both"', light = "brightness (1.3)", glow = "look of the lamps (glow)", ends = "true: closed at both ends" },
	rise = 0.16, floor = true,
	make = function(pen: any, o: any, w: any)
		local L, W, H = o.long or 32, o.w or 12, o.h or 13
		walkable(pen, w, W, L)
		pen:box(W + 2.4, 1.2, L, 0, -1.6, 0, "trim", { name = "Hull" })
		pen:box(W - 4, 0.4, L, 0, -0.4, 0, "floor", { name = "Floor" })
		for _, s in { -1, 1 } do
			pen:box(1.6, 0.4, L, s * (W / 2 - 1.2), -0.4, 0, "path", { name = "Floor" })
			pen:box(0.3, 0.46, L, s * (W / 2 - 2.15), -0.4, 0, "accent")
			local glass = o.windows == "both" or o.windows == (if s < 0 then "left" else "right")
			if glass then
				pen:box(1.2, 3, L, s * (W / 2 + 0.6), 0, 0, "wall2", { name = "Wall" })
				pen:box(0.4, H - 6, L, s * (W / 2 + 0.6), 3, 0, "glass", { name = "Glass" })
			else
				pen:box(1.2, H - 3, L, s * (W / 2 + 0.6), 0, 0, "wall", { name = "Wall" })
				pen:box(0.3, 0.4, L, s * (W / 2 - 0.1), 4.3, 0, "accent2", { name = "Stripe" })
			end
			pen:bar(1, 4.6, L - 0.1, s * (W / 2 - 1.2), H - 1.3, 0, "wall2", { rz = s * 45, name = "Wall" })
			pen:box(0.5, 0.8, L, s * (W / 2 - 0.25), 0, 0, "trim", { name = "Foot" })
		end
		pen:box(W - 2, 1.2, L, 0, H, 0, "ceiling", { name = "Ceiling" })
		local n = math.max(1, math.floor(L / 8 + 0.5))
		for i = 0, n do
			local z = math.clamp(-L / 2 + i * L / n, -L / 2 + 0.56, L / 2 - 0.56)
			for _, s in { -1, 1 } do
				pen:box(0.9, H - 2.8, 1, s * (W / 2 - 0.4), 0, z, "trim")
				pen:bar(0.9, 4.4, 1.05, s * (W / 2 - 1.6), H - 1.6, z, "trim", { rz = s * 45, pass = true })
			end
			pen:box(W - 5.4, 0.7, 1, 0, H - 0.65, z, "trim", { pass = true })
			if i < n then
				local mid = z + L / n / 2
				local lamp = pen:box(1.2, 0.2, L / n - 2.6, 0, H - 0.2, -L / 2 + (i + 0.5) * L / n, o.glow or "glow", { name = "Light", pass = true })
				if i % 2 == 0 then
					pen:light(lamp, "Surface", { brightness = o.light or 1.3, range = 22, angle = 140, face = "Bottom" })
				end
			end
		end
	end,
}

Station["space-door"] = {
	say = "A sliding door of two halves in a thick frame, 12 wide and 11 high; the halves have the tag Door.", size = { 15, 13, 3 }, folder = "Buildings",
	options = { open = "0 to 1: how far open (0.75)", text = "words over the door", look = "colour of the halves (door)", outside = "true: the words only on the front" },
	make = function(pen: any, o: any)
		for _, s in { -1, 1 } do
			pen:box(1.6, 12, 2.6, s * 6.8, 0, 0, "trim")
			local half = pen:group("Door", s * (3 + 3 * (o.open or 0.75) * 0.94), 0, 0)
			half:box(6, 11, 0.7, 0, 0, 0, o.look or "door", { name = "Leaf" })
			half:box(5, 3.4, 0.8, 0, 5.4, 0, "glass", { name = "Pane" })
			half:box(0.5, 10.9, 0.9, -s * 2.82, 0.04, 0, "trim")
			half:bar(5.4, 0.5, 0.86, 0, 2.6, 0, "white", { rz = s * 32, pass = true, name = "Stripe" })
			half:tag(half.model, "Door", { Open = (o.open or 0.75) > 0.4, Slide = s * 6 })
		end
		pen:box(15.2, 1.6, 2.6, 0, 11, 0, "trim")
		for _, z in { -1, 1 } do
			pen:box(9, 0.3, 0.3, 0, 11.3, z * 1.35, "glow2", { name = "Light", pass = true })
		end
		if o.text then
			for _, turn in if o.outside then { 0 } else { 0, 180 } do
				local plate = pen:at(0, 13.4, 0, turn):bar(8, 1.6, 0.4, 0, 0, 0.6, "board", { name = "Plate" })
				pen:text(plate, "Back", o.text, { glow = 1.4, wide = 0.84 })
			end
		end
	end,
}

Station.module = {
	say = "A small station room with a sliding door, a bunk, a desk and a window: the house of a station.", size = { 28, 15, 24 }, folder = "Buildings", flat = 4,
	options = { w = "width (24)", d = "depth (20)", text = "name over the door", kind = "bunks, lab or empty (bunks)" },
	rise = 0.16, floor = true,
	make = function(pen: any, o: any, w: any)
		local W, D = o.w or 24, o.d or 20
		walkable(pen, w, W, D)
		room(pen, W, D, 13, { doors = { "front" }, windows = { "back" }, light = 1.2 })
		Station["space-door"].make(pen:at(0, 0, D / 2 + 1.6), { text = o.text, open = 0.8, outside = true })
		if o.kind ~= "empty" then
			for _, x in { -1, 1 } do -- posts of the bunks
				for _, z in { -1, 1 } do
					pen:box(0.4, 9, 0.4, -W / 2 + 3.2 + x * 2.2, 0, -D / 2 + 6 + z * 4.4, "trim", { name = "Post" })
				end
			end
			for _, y in { 1.2, 6.2 } do
				local b = pen:at(-W / 2 + 3.2, y, -D / 2 + 6)
				b:box(4.6, 0.6, 9, 0, 0, 0, "trim")
				b:box(4.2, 0.6, 8.4, 0, 0.6, 0, "cloth2")
				b:box(4.3, 0.4, 5, 0, 1, 1.4, if y < 3 then "accent2" else "accent")
				b:box(3, 0.6, 1.4, 0, 1.1, -3.2, "white")
			end
			Station.console.make(pen:at(W / 2 - 3.4, 0, -D / 2 + 6, -90), {})
			Station.cargo.make(pen:at(W / 2 - 3.4, 0, D / 2 - 4), {})
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- things

Station.console = {
	say = "A desk with slanted screens, buttons and a seat.", size = { 9, 6.4, 8 }, folder = "Props", options = { text = "words on the main screen", look = "look of the screens (glow2)", seat = "false: no seat" },
	make = function(pen: any, o: any)
		local look = o.look or "glow2"
		pen:box(8.6, 2.62, 2.2, 0, 0, -0.6, "wall")
		pen:box(8.8, 0.5, 2.8, 0, 0, -0.36, "trim")
		pen:bar(8.8, 0.4, 2.6, 0, 2.8, 0.1, "trim", { rx = 14 })
		for i = -3, 3 do
			pen:bar(0.7, 0.26, 0.5, i * 1.1, 2.95, 0.6, ({ "accent", "go", "white", "gold" })[(i + 3) % 4 + 1], { rx = 14, pass = true, name = "Button" })
		end
		for i = -1, 1 do
			local s = pen:at(i * 3, 3.02, -1.06, i * -16, -10)
			s:box(2.9, 2.5, 0.3, 0, 0, 0, "dark", { name = "Screen" })
			s:box(2.5, 2, 0.2, 0, 0.25, -0.22, "wall2", { pass = true }) -- desks are seen from behind as well
			s:box(2.56, 0.4, 0.2, 0, 0.6, -0.27, if i == 0 then "accent" else "accent2", { pass = true })
			local face = s:box(2.6, 2.2, 0.1, 0, 0.15, 0.17, if i == 0 then look else "accent2", { name = "Screen", pass = true })
			if i == 0 then
				s:text(face, "Back", o.text or "ALL SYSTEMS CALM", { color = "0C2C30", glow = 1, pixels = 40 })
				s:light(face, "Surface", { brightness = 1.2, range = 8, angle = 110, face = "Back" })
			else
				for k = 0, 2 do
					s:box(1.2 + k * 0.3, 0.2, 0.12, -0.3, 0.6 + k * 0.6, 0.18, "white", { pass = true })
				end
			end
		end
		if o.seat ~= false then
			local c = pen:at(0, 0, 3.4, 180)
			c:pole(0.3, 2.4, 0, 0, 0, "trim")
			c:pole(1.5, 0.6, 0, 0.2, 0, "metal")
			c:box(2.4, 0.6, 2.2, 0, 1.7, 0, "accent")
			c:bar(2.3, 2.8, 0.5, 0, 3.6, -1, "accent", { rx = -8 })
		end
	end,
}

Station.cargo = {
	say = "Two or three station boxes with coloured corners.", size = { 7, 7, 6 }, folder = "Props", lazy = 12, options = { n = "1 to 3 (3)" },
	make = function(pen: any, o: any)
		local random = pen.random
		local function box(p: any, s: number, look: string)
			p:box(s, s * 0.82, s, 0, 0.1, 0, "wall2")
			p:box(s * 1.04, 0.45, s * 1.04, 0, 0, 0, "trim")
			p:box(s * 1.04, 0.45, s * 1.04, 0, s * 0.76, 0, "trim")
			p:box(s * 0.5, s * 0.3, s * 1.03, 0, s * 0.26, 0, look, { name = "Label" })
			for _, x in { -1, 1 } do
				p:box(0.5, s * 0.8, s * 1.05, x * s * 0.4, 0.1, 0, look)
			end
		end
		box(pen:at(-1.4, 0, 0, random:number(-5, 5)), 4, "accent")
		if (o.n or 3) > 1 then
			box(pen:at(2.4, 0, 0.6, random:number(6, 18)), 3, "accent2")
		end
		if (o.n or 3) > 2 then
			box(pen:at(-1, 3.46, 0, random:number(10, 26)), 2.8, "gold")
		end
	end,
}

Station["holo-table"] = {
	say = "A round table with a slowly turning planet of light (tag Spin).", size = { 11, 9, 11 }, folder = "Props", stem = 5, options = { r = "radius (5)" },
	make = function(pen: any, o: any)
		local r = o.r or 5
		pen:pole(0.5, r * 1.5, 0, 0, 0, "trim")
		pen:pole(2.4, r * 1.1, 0, 0.4, 0, "wall")
		pen:pole(0.6, r * 2, 0, 2.6, 0, "trim")
		pen:pole(0.12, r * 1.7, 0, 3.18, 0, "window", { name = "Screen", pass = true })
		local holo = pen:group("Holo", 0, 6.2, 0, 20, 0, 14)
		local ball = holo:ball(3.4, 0, 0, 0, "glow2", { Transparency = 0.55, pass = true, name = "Planet" })
		holo:ball(2.4, 0, 0, 0, "accent2", { Transparency = 0.2, pass = true, name = "Planet" })
		holo:pole(0.06, 6.4, 0, 0, 0, "glow2", { Transparency = 0.6, pass = true, name = "Ring" })
		holo:ball(0.6, 2.9, 0.1, 0.8, "glow", { pass = true, name = "Moon" })
		holo:tag(holo.model, "Spin", { PerMinute = 6, Axis = "Y" })
		pen:light(ball, "Point", { brightness = 0.6, range = 14 })
		for i = 0, 5 do
			local p = pen:at(0, 0, 0, i * 60)
			p:bar(1.6, 0.2, 0.7, 0, 3.24, r - 0.7, "dark", { pass = true })
		end
	end,
}

Station.reactor = {
	say = "The heart of a station: a column of light in glass, rings that turn, cables and a rail around it. A landmark; needs a room 34 high or open space.", size = { 30, 36, 30 }, folder = "Buildings", flat = 6,
	options = { high = "height of the column (30)", look = "look of the light (flame)", rail = "false: no rail" },
	make = function(pen: any, o: any)
		local high, look = o.high or 30, o.look or "flame"
		pen:pole(1.2, 26, 0, 0, 0, "trim")
		pen:pole(0.4, 24.4, 0, 1.1, 0, "path")
		pen:pole(0.5, 17, 0, 1.3, 0, "accent")
		pen:pole(3.4, 14, 0, 1.4, 0, "wall")
		pen:pole(0.7, 14.8, 0, 3.4, 0, "trim")
		pen:pole(high - 8, 8.6, 0, 4.8, 0, "glass", { name = "Tube", Transparency = 0.72 })
		local core = pen:pole(high - 8, 3.6, 0, 4.8, 0, look, { name = "Core", pass = true })
		pen:light(core, "Point", { brightness = 1, range = 38, shadows = true })
		pen:pole(4, 14, 0, high - 3.2, 0, "wall")
		pen:pole(0.7, 14.8, 0, high - 3.8, 0, "trim")
		for i = 0, 5 do -- struts
			local p = pen:at(0, 0, 0, i * 60)
			p:box(1.2, high - 7, 1.2, 0, 4, 6.2, "trim")
			p:box(0.5, high - 9, 0.5, 0, 5, 6.9, "accent", { pass = true })
			p:beam({ 0, 1.6, 12 }, { 0, 4.4, 6.6 }, 1.2, 1.2, "dark", { pass = true, name = "Cable" })
		end
		for k, y in { 9, 15, 21 } do
			local ring = pen:group("Ring", 0, y, 0, k * 20, 0, if k == 2 then 9 else -7)
			for i = 0, 7 do
				local p = ring:at(0, 0, 0, i * 45)
				p:box(4.6, 0.9, 0.9, 0, 0, 5.1, if i % 2 == 0 then "white" else "accent", { pass = true, name = "Ring" })
			end
			ring:tag(ring.model, "Spin", { PerMinute = if k == 2 then -8 else 6, Axis = "Y" })
		end
		if o.rail ~= false then
			for i = 0, 11 do
				if i % 3 ~= 1 then
					local p = pen:at(0, 1.2, 0, i * 30)
					p:box(6.4, 0.4, 0.5, 0, 3, 11.9, "accent", { name = "Rail" })
					p:box(6, 2.2, 0.16, 0, 0.6, 11.9, "glass", { name = "Glass" })
					p:box(0.5, 3.2, 0.5, -3.1, 0, 11.9, "trim", { name = "Post" })
					p:box(0.5, 3.2, 0.5, 3.1, 0, 11.9, "trim", { name = "Post" })
				end
			end
		end
	end,
}

Station["panel-wall"] = {
	say = "A free wall of station panels along points.", size = { 24, 10, 1.4 }, line = true, folder = "Buildings", options = { high = "height (10)", glass = "true: a long window" },
	make = function(pen: any, o: any, w: any)
		local points = o.points or { o.from or { o.x or 0, o.z or 0 }, o.to or { (o.x or 0) + 24, o.z or 0 } }
		for i = 1, #points - 1 do
			local a, b = points[i], points[i + 1]
			local dx, dz = b[1] - a[1], b[2] - a[2]
			local long = math.sqrt(dx * dx + dz * dz)
			local y = o.y or w:height((a[1] + b[1]) / 2, (a[2] + b[2]) / 2) or 0
			side(pen:at((a[1] + b[1]) / 2, y, (a[2] + b[2]) / 2, math.deg(math.atan2(-dz, dx))), long, o.high or 10, nil, o.glass, i)
		end
	end,
}

-- The shell of a station: few large pieces, repeated. A foot that slopes, a wall, a head that leans over with a band of light in it.
Station["ring-wall"] = {
	say = "A round wall of large white shells with a band of light in its head and windows to the stars: closes a deck on all sides.", size = { 230, 26, 230 }, folder = "Ground", air = true,
	options = { r = "radius (110)", high = "height (24)", windows = "every how many shells one is a window (3, 0 = none)", from = "first angle (0)", to = "last angle (360)", look = "look of the shells (wall)" },
	make = function(pen: any, o: any)
		local r, high = o.r or 110, o.high or 24
		local from, to = o.from or 0, o.to or 360
		local n = math.max(3, math.floor((to - from) / 360 * 2 * math.pi * r / 18 + 0.5))
		local step = (to - from) / n
		local w = 2 * r * math.tan(math.rad(step / 2)) + 0.1
		local every = o.windows or 3
		local look = o.look or "wall"
		for i = 0, n - 1 do
			local a = from + (i + 0.5) * step
			local p = pen:at(math.sin(math.rad(a)) * r, 0, math.cos(math.rad(a)) * r, a + 180)
			local open = every > 0 and i % every == 1
			p:wedge(w, 3.4, 3.4, 0, 0, 1.6, "base", { ry = 180, name = "Foot" })
			if open then
				p:box(w - 1.8, 4, 2, 0, 0, -1, look, { name = "Wall" })
				p:box(w - 1.8, high - 13.6, 0.5, 0, 4, -1, "glass", { name = "Glass" })
				p:box(w - 1.8, 3.6, 2, 0, high - 9.6, -1, look, { name = "Wall" })
				p:box(w - 1.6, 0.8, 2.7, 0, 3.6, -1, "trim", { name = "Frame" })
				p:box(w - 1.6, 0.8, 2.7, 0, high - 10, -1, "trim", { name = "Frame" })
			else
				p:box(w - 0.5, high - 6, 2, 0, 0, -1, look, { name = "Wall" })
				p:box(w - 2.6, high - 12, 0.6, 0, 5, 0.2, "wall2", { name = "Panel" })
				if i % every == 0 then
					p:box(w - 6, 0.6, 0.5, 0, high - 9.4, 0.5, "accent", { name = "Line", pass = true })
				end
			end
			p:bar(w, 6.4, 2.2, 0, high - 3, 1.3, look, { rx = 38, name = "Head" })
			p:box(w, 2, 4, 0, high - 1.2, 2.6, "wall2", { name = "Head" })
			local band = p:box(w - 2, 0.35, 0.9, 0, high - 1.55, 3.7, "flame", { name = "Light", pass = true })
			if i % 4 == 0 then
				pen:light(band, "Surface", { brightness = 1.2, range = 34, angle = 130, face = "Bottom" })
			end
			local rib = pen:at(math.sin(math.rad(a + step / 2)) * r, 0, math.cos(math.rad(a + step / 2)) * r, a + step / 2 + 180)
			rib:box(1.7, high - 5, 3.2, 0, 0, -0.6, "trim", { name = "Rib" })
			rib:bar(1.7, 7, 2.6, 0, high - 3.2, 1.5, "trim", { rx = 38, name = "Rib" })
		end
	end,
}

Station.pipes = {
	say = "Pipes with rings and a valve for the foot of a wall.", size = { 12, 6, 2 }, folder = "Props", options = { w = "length (12)" },
	make = function(pen: any, o: any)
		local w = o.w or 12
		for i, look in { "metal", "accent2", "metal" } do
			pen:roll(w, 1 - i * 0.16, 0, 0.8 + i * 1.3, 0.2, look, { name = "Pipe" })
			for _, x in { -w * 0.32, w * 0.32 } do
				pen:roll(0.5, 1.4 - i * 0.16, x, 0.8 + i * 1.3, 0.2, "trim", { pass = true, name = "Ring" })
			end
		end
		pen:pole(0.3, 1.8, 0, 3.26, 1.1, "accent", { rx = 90, pass = true, name = "Valve" })
		pen:box(0.4, 0.4, 0.8, 0, 3.2, 0.8, "trim", { pass = true, name = "Valve" })
		pen:box(0.8, 5.8, 1.6, -w / 2 + 0.6, 0, 0, "trim")
		pen:box(0.8, 5.8, 1.6, w / 2 - 0.6, 0, 0, "trim")
	end,
}

Station.antenna = {
	say = "A dish on a mast that looks to the sky.", size = { 14, 20, 14 }, folder = "Buildings", options = { s = "size of the dish (12)" },
	make = function(pen: any, o: any)
		local s = o.s or 12
		pen:pole(1, 7, 0, 0, 0, "trim")
		pen:pole(10.6, 1.8, 0, 1, 0, "wall")
		pen:pole(0.6, 2.6, 0, 6, 0, "accent")
		local d = pen:at(0, 11.4, 0, 20, 38)
		for i = 0, 3 do
			d:pole(0.7, s * (0.42 + i * 0.2), 0, i * 0.55, 0, if i == 3 then "white" else "wall", { name = "Dish" })
		end
		d:pole(4.4, 0.4, 0, 2.4, 0, "trim")
		d:ball(1.1, 0, 7, 0, "accent")
		for i = 0, 2 do
			d:at(0, 0, 0, i * 120):beam({ 0, 2.6, s * 0.42 }, { 0, 6.8, 0 }, 0.25, 0.25, "trim", { pass = true })
		end
	end,
}

Station.shuttle = {
	say = "A small space ship on its legs with an open ramp.", size = { 26, 13, 34 }, folder = "Buildings", lazy = 0, options = { look = "colour of the stripes (accent)" },
	make = function(pen: any, o: any)
		local look = o.look or "accent"
		local b = pen:at(0, 3.4, 0)
		b:box(9, 6, 20, 0, 0, -1, "white")
		b:box(10.4, 3, 16, 0, 1.2, -2, "wall2")
		b:wedge(9, 4, 7, 0, 0, 12.5, "white", { ry = 180 })
		b:wedge(6.6, 3.4, 6, 0, 4, 7.6, "dark", { ry = 180, name = "Glass", Reflectance = 0.25 })
		b:box(6.6, 2.2, 10, 0, 6, -0.4, "white")
		b:box(9.2, 0.8, 19.6, 0, 4.4, -1, look)
		for _, x in { -1, 1 } do
			b:bar(9, 0.8, 9, x * 8.4, 1.6, -5, "white", { rz = x * -7, name = "Wing" })
			b:bar(2.4, 0.9, 9.2, x * 11.8, 1.1, -5, look, { rz = x * -7, name = "Wing" })
			b:roll(9, 3.4, x * 7.2, 2.6, -8, "wall2", { ry = 90, name = "Engine" })
			b:roll(1, 3.8, x * 7.2, 2.6, -3.8, "trim", { ry = 90, name = "Engine" })
			local fire = b:roll(0.4, 2.8, x * 7.2, 2.6, -12.6, "glow2", { ry = 90, name = "Engine light", pass = true })
			b:light(fire, "Point", { brightness = 1.2, range = 14 })
			for _, z in { -7, 6 } do
				b:beam({ x * 3.4, 0.4, z }, { x * 4.6, -3, z }, 0.7, 0.7, "trim", { name = "Leg" })
				b:pole(0.4, 2, x * 4.6, -3.4, z, "trim", { name = "Leg" })
			end
		end
		b:wedge(0.8, 7, 7, 0, 6, -8, look, { name = "Fin" })
		b:beam({ 0, 0.2, -11 }, { 0, -3.2, -17 }, 0.5, 5.4, "metal", { name = "Ramp" })
		b:box(5.6, 5, 0.3, 0, 0.4, -11.1, "dark", { name = "Hatch" })
	end,
}

return Station

--!strict
-- @part world/pieces/shells | a set of rounded station parts that fit each other: wall, window, door, bay, corner, pillar, low wall, light ring, ring roof; and a garden tree, a rover, a service bot | needs world/pen, world/solid
--
-- One profile runs through all of them: a foot that curves out of the floor, a straight wall, a head that leans over with a band of light.
-- Every wall part is 16 studs wide (w), 14 high (h), stands with its face at z = 0 of the pen and looks to +z. Its depth goes to -z.
-- Put them side by side, or in a ring: n parts of width 2 * r * tan(180 / n) close a circle of radius r. A rib covers every joint.

local Solid = require("../base/solid") :: any

local Shells: { [string]: any } = {}

local sin, cos, rad, tan, max, floor, sqrt, atan2, deg = math.sin, math.cos, math.rad, math.tan, math.max, math.floor, math.sqrt, math.atan2, math.deg
local PASS = { pass = true }

-- The profile from the floor to the head: { z, y }. h is the whole height.
local function profile(h: number): { { number } }
	return { { 1.9, 0 }, { 0.95, 0.3 }, { 0.3, 0.95 }, { 0, 2 }, { 0, h - 3.6 }, { 0.35, h - 2.4 }, { 1.2, h - 1.3 }, { 2.6, h - 0.55 }, { 4.2, h - 0.2 } }
end

-- Lays boards along the profile, between the points `from` and `to`. out: studs in front of the profile
local function shell(pen: any, w: number, h: number, look: string, from: number, to: number, thick: number, out: number, name: string?)
	local p = profile(h)
	for i = from, to - 1 do
		local a, b = p[i], p[i + 1]
		local dz, dy = b[1] - a[1], b[2] - a[2]
		local long = sqrt(dz * dz + dy * dy)
		-- the outside of the board lies on the profile
		local nz, ny = dy / long, -dz / long
		local z, y = (a[1] + b[1]) / 2 + nz * (out - thick / 2), (a[2] + b[2]) / 2 + ny * (out - thick / 2)
		pen:bar(w, long + thick * 0.22, thick, 0, y, z, look, { rx = deg(atan2(dz, dy)), name = name or "Shell" })
	end
end

local function rib(pen: any, x: number, h: number, w: number, look: string)
	shell(pen:at(x, 0, 0), w, h, look, 1, 9, 0.9, 0.42, "Rib")
end

-- what all wall parts share: head, foot, ribs, the band of light under the head
local function around(pen: any, w: number, h: number, o: any, body: boolean)
	local wall = o.look or "wall"
	if body then
		shell(pen, w, h, wall, 4, 5, 0.6, 0)
	end
	shell(pen, w, h, wall .. "-", 1, 4, 0.6, 0)
	shell(pen, w, h, wall, 5, 9, 0.6, 0)
	pen:box(w, 0.9, 1.2, 0, h - 0.5, 3.9, "trim", { name = "Head" })
	local band = pen:box(w - 1.6, 0.16, 0.7, 0, h - 0.62, 3.2, "glow", { pass = true, name = "Light" })
	if o.light then
		pen:light(band, "Surface", { color = "EAF4FF", brightness = 1.1, range = 18, angle = 130, face = "Bottom" })
	end
	if o.ribs ~= false then
		rib(pen, -w / 2, h, 1.3, "trim")
		if o.last then
			rib(pen, w / 2, h, 1.3, "trim")
		end
	end
end

local WALL = {
	w = "width (16)", h = "height (14)", look = "look of the shell (wall)", ribs = "false: no rib at its left edge", last = "true: a rib at the right edge too", light = "true: the band throws light",
}
local function options(more: { [string]: string }): { [string]: string }
	local all = table.clone(WALL)
	for key, value in more do
		all[key] = value
	end
	return all
end

Shells["shell-wall"] = {
	say = "A wall part of a station with a curved foot and an overhanging head. With a panel, a screen, a vent, a locker or a hose on it.", size = { 16, 14, 5 }, folder = "Buildings", lazy = 0, air = true,
	options = options({ kind = "panel, screen, vent, lockers or stripe (panel)", text = "words on the screen" }),
	make = function(pen: any, o: any)
		local w, h = o.w or 16, o.h or 14
		around(pen, w, h, o, true)
		local kind = o.kind or "panel"
		local y0, high = 2.6, h - 7
		if kind == "screen" then
			pen:bar(w * 0.6, high - 0.6, 0.5, 0, y0 + high / 2, 0.1, "trim", { name = "Frame" })
			local tall = high - 1.5
			local screen = pen:bar(w * 0.6 - 0.9, tall * 0.66, 0.3, 0, y0 + high / 2 + tall * 0.17, 0.3, "pane", { name = "Screen" })
			pen:bar(w * 0.6 - 0.9, tall * 0.36, 0.3, 0, y0 + high / 2 - tall * 0.32, 0.28, "pane")
			pen:text(screen, "Back", o.text or "DECK 4\nALL SYSTEMS CALM", { color = "A9E6EC", glow = 1.4, wide = 0.84, high = 0.8 })
			for i = 0, 5 do
				pen:bar(0.5, 0.5 + (i * 7 % 5) * 0.34, 0.2, -w * 0.24 + i * 0.8, y0 + 1.3 + (i * 7 % 5) * 0.17, 0.42, "glow2", { pass = true, name = "Screen" })
			end
		elseif kind == "vent" then
			pen:bar(6, 3.6, 0.5, -w * 0.18, y0 + 2.4, 0.08, "trim", { name = "Vent" })
			for i = 0, 5 do
				pen:bar(5.2, 0.24, 0.5, -w * 0.18, y0 + 1.1 + i * 0.52, 0.24, "dark", { rx = 24, pass = true, name = "Vent" })
			end
			for i = 0, 1 do
				pen:tube({ w * 0.2 + i * 1.4, 2, 0.5 }, { w * 0.2 + i * 1.4, h - 3.6, 0.5 }, 0.8, if i == 0 then "accent" else "metal", { name = "Pipe" })
				pen:bar(1.2, 0.5, 1, w * 0.2 + i * 1.4, y0 + 3, 0.5, "trim", PASS)
			end
		elseif kind == "lockers" then
			local n = floor((w - 3) / 2.6)
			for i = 0, n - 1 do
				local x = -(n - 1) * 1.3 + i * 2.6
				pen:bar(2.4, high + 0.6, 1.2, x, y0 + high / 2 - 0.3, 0.3, if i % 3 == 1 then "accent" else "wall2", { name = "Locker" })
				pen:bar(1.4, 0.18, 0.2, x, y0 + high - 0.9, 0.92, "dark", PASS)
				pen:bar(0.24, 0.9, 0.3, x + 0.8, y0 + high * 0.4, 0.94, "metal", PASS)
			end
		else -- a sunk field with a line of colour
			pen:bar(w - 4, high - 0.4, 0.3, 0, y0 + high / 2, 0.04, "wall2", { name = "Panel" })
			pen:bar(w - 4.9, high - 1.3, 0.3, 0, y0 + high / 2, 0.1, "wall", { name = "Panel" })
			if kind == "stripe" or pen.random:chance(0.5) then
				pen:bar(w - 4.9, 0.5, 0.3, 0, y0 + 1.4, 0.16, "accent", { pass = true, name = "Stripe" })
			end
			pen:bar(1.6, 2.2, 0.4, w * 0.28, y0 + high * 0.62, 0.22, "trim", PASS)
			pen:bar(1.1, 0.8, 0.3, w * 0.28, y0 + high * 0.68, 0.36, "glow2", { pass = true, name = "Screen" })
		end
	end,
}

-- A frame with round corners around an opening of w x h with its foot at the pen: straight bars and three short ones at each corner.
local function frame(pen: any, w: number, h: number, r: number, thick: number, deep: number, look: string, foot: boolean?)
	local t = thick / 2 - 0.04 -- it reaches a hair over the edge of the hole
	pen:bar(w - 2 * r, thick, deep, 0, h + t, 0, look, { name = "Frame" })
	for _, s in { -1, 1 } do
		local low = if foot then 0 else r
		pen:bar(thick, h - r - low, deep, s * (w / 2 + t), low + (h - r - low) / 2, 0, look, { name = "Frame" })
		for _, up in if foot then { 1 } else { 1, -1 } do
			local cx, cy = s * (w / 2 - r), if up > 0 then h - r else r
			for i = 0, 2 do
				local a = rad(15 + i * 30)
				local long = (r + thick) * 2 * tan(rad(15)) + 0.05
				pen:bar(long, thick, deep + i * 0.01, cx + s * sin(a) * (r + t), cy + up * cos(a) * (r + t), 0, look, { rz = -s * up * deg(a), name = "Frame" })
			end
		end
	end
	if not foot then
		pen:bar(w - 2 * r, thick, deep, 0, -t, 0, look, { name = "Frame" })
	end
end

-- Fills the four (or two) corners of a square hole behind such a frame.
local function corners(pen: any, w: number, h: number, r: number, deep: number, z: number, look: string, foot: boolean?)
	for _, s in { -1, 1 } do
		for _, up in if foot then { 1 } else { 1, -1 } do
			local x, y = s * w / 2, if up > 0 then h else 0
			Solid.tri(pen, { x, y, z }, { x - s * r * 0.8, y, z }, { x, y - up * r * 0.8, z }, look, deep, { name = "Shell" })
		end
	end
end

Shells["shell-window"] = {
	say = "A wall part with a large window with round corners.", size = { 16, 14, 5 }, folder = "Buildings", lazy = 0, air = true, options = options({ glass = "false: no pane" }),
	make = function(pen: any, o: any)
		local w, h = o.w or 16, o.h or 14
		around(pen, w, h, o, false)
		local ww, hh, y = w - 3.6, h - 6.4, 2.5
		pen:at(0, 2, -0.3):wall(w, h - 5.6, 0.6, o.look or "wall", { { -ww / 2, ww / 2, y - 2, y - 2 + hh } })
		corners(pen:at(0, y, 0), ww, hh, 2.2, 0.6, -0.3, o.look or "wall")
		frame(pen:at(0, y, 0.1), ww, hh, 2.2, 0.8, 1.2, "trim")
		if o.glass ~= false then
			pen:box(ww + 0.4, hh + 0.4, 0.2, 0, y - 0.2, -0.35, "glass", { name = "Pane", Transparency = 0.88 })
		end
	end,
}

Shells["shell-door"] = {
	say = "A wall part with a sliding door in a thick frame with round corners, and a name above it.", size = { 16, 14, 5 }, folder = "Buildings", lazy = 0, air = true,
	options = options({ text = "the name above the door", open = "0 shut to 1 open (0)", accent = "look of the stripe (accent)" }),
	make = function(pen: any, o: any)
		local w, h = o.w or 16, o.h or 14
		around(pen, w, h, o, false)
		local ww, hh = 7.6, 8.6
		pen:at(0, 0, -0.3):wall(w, h - 3.6, 0.6, o.look or "wall", { { -ww / 2, ww / 2, 0, hh } })
		corners(pen, ww, hh, 2, 0.6, -0.3, o.look or "wall", true)
		-- the foot makes way for the frame
		frame(pen:at(0, 0, 1), ww, hh, 2, 1.5, 2.6, "trim", true)
		frame(pen:at(0, 0, 2.2), ww + 0.5, hh + 0.25, 2.1, 0.3, 0.4, o.accent or "accent", true)
		local slide = (o.open or 0) * ww * 0.42
		for _, s in { -1, 1 } do
			local leaf = pen:group("Door", s * (ww / 4 + slide), 0, -0.7)
			leaf:box(ww / 2, hh, 0.5, 0, 0, 0, "wall2", { name = "Leaf" })
			leaf:beam({ -s * ww * 0.2, 0.8, 0.28 }, { s * ww * 0.14, hh * 0.56, 0.28 }, 0.7, 0.24, "trim", PASS)
			leaf:beam({ s * ww * 0.14, hh * 0.56, 0.28 }, { -s * ww * 0.2, hh * 0.9, 0.28 }, 0.7, 0.24, "trim", PASS)
			leaf:box(0.3, hh * 0.5, 0.3, -s * (ww / 4 - 0.2), hh * 0.24, 0.24, o.accent or "accent", PASS)
		end
		pen:box(ww, 0.3, 3, 0, 0, 0.4, "trim-", { name = "Sill" })
		if o.text then
			local board = pen:bar(7, 1.3, 0.4, 0, hh + 2.6, 1.4, "dark", { name = "Sign" })
			pen:text(board, "Back", o.text, { color = "DDF1F4", glow = 1.2, wide = 0.86, high = 0.66 })
		end
		pen:bar(1.2, 1.7, 0.4, ww / 2 + 2.6, 4.6, 0.2, "dark", PASS)
		pen:bar(0.8, 0.5, 0.3, ww / 2 + 2.6, 5, 0.34, "glow2", { pass = true, name = "Screen" })
	end,
}

-- Rooms one looks into: what stands in them, and who works there is up to the plan. The pen stands at the opening; -deep is the back wall.
local BAY: { [string]: (any, number, number, number) -> () } = {
	hydro = function(pen: any, w: number, h: number, deep: number)
		local random = pen.random
		for row = 0, 2 do
			local y = 0.4 + row * 3.1
			for _, s in { -1, 1 } do
				local side = pen:at(s * (w / 2 - 1.3), y, -deep / 2 - 0.5)
				side:box(1.9, 0.5, deep - 3, 0, 0, 0, "wall2", { name = "Tray" })
				side:box(1.5, 0.12, deep - 3.6, 0, 2.7, 0, "glow", { pass = true, name = "Light" })
				for i = 0, 4 do
					local k = random:number(1.4, 1.9)
					side:form("clump", k * 1.1, k, k * 1.1, 0, 0.5 + k / 2, -deep / 2 + 2.6 + i * (deep - 5) / 4, if (i + row) % 3 == 0 then "leaf2~" else "leaf~", { ry = random:number(0, 360), pass = true, shape = i % 2 + 1, name = "Plant" })
				end
			end
		end
		pen:box(w * 0.42, 2.6, 2, 0, 0.3, -deep + 2, "wall2", { name = "Bench" })
		pen:box(w * 0.42 + 0.4, 0.3, 2.3, 0, 2.9, -deep + 2, "trim")
		for i = -1, 1 do
			pen:pole(1, 0.9, i * 1.5, 3.2, -deep + 2, if i == 0 then "accent" else "cloth2", { pass = true, name = "Pot" })
			pen:form("clump", 1.4, 1.4, 1.4, i * 1.5, 4.8, -deep + 2, "leaf2~", { pass = true, name = "Plant", shape = 1 })
		end
	end,
	workshop = function(pen: any, w: number, h: number, deep: number)
		Shells.rover.make(pen:at(0.4, 1.4, -deep * 0.5, 34), {})
		for _, s in { -1, 1 } do -- the lift
			pen:box(1.2, 1.2, 5, s * 2.4, 0.3, -deep * 0.5, "accent", { name = "Lift" })
		end
		pen:box(w - 3, 0.4, 1.6, 0, 3.4, -deep + 1.4, "trim")
		for _, s in { -1, 1 } do
			pen:box(0.6, 3.1, 1.4, s * (w / 2 - 2.4), 0.3, -deep + 1.4, "trim")
		end
		pen:box(w - 3, 2.8, 0.3, 0, 4.4, -deep + 0.5, "dark", { name = "Board" })
		for i = 0, 6 do -- tools
			pen:bar(0.34, 1.7 - i % 3 * 0.4, 0.3, -w / 2 + 2.6 + i * (w - 5.2) / 6, 5.8, -deep + 0.8, if i % 3 == 1 then "accent" else "metal+", { rz = i % 2 * 10 - 5, pass = true, name = "Tool" })
		end
		for i = 0, 1 do
			pen:box(2.2, 1.4, 1.2, -2.6 + i * 4.6, 3.8, -deep + 1.4, if i == 0 then "accent" else "metal", PASS)
		end
	end,
	medical = function(pen: any, w: number, h: number, deep: number)
		for _, s in { -1, 1 } do
			local bed = pen:at(s * w * 0.22, 0, -deep + 4)
			bed:box(2.9, 1.5, 6.4, 0, 0.3, 0, "wall2-", { name = "Bed" })
			bed:box(2.7, 0.7, 6.2, 0, 1.8, 0, "white", { name = "Bed" })
			bed:box(2.1, 0.5, 1.3, 0, 2.5, -2.2, "cloth2", PASS)
			bed:box(2.74, 0.24, 2.6, 0, 2.36, 1.6, "accent", PASS)
			bed:bar(2.4, 1.6, 0.3, 0, 6, -3.5, "dark", { name = "Screen" })
			for i = 0, 4 do
				bed:bar(0.26, 0.3 + (i * 3 % 4) * 0.26, 0.2, -0.8 + i * 0.4, 6, -3.3, "glow2", { pass = true, name = "Screen" })
			end
		end
		pen:bar(3, 0.8, 0.2, 0, 8, -deep + 0.4, "accent", PASS)
		pen:bar(0.8, 3, 0.22, 0, 8, -deep + 0.4, "accent", PASS)
	end,
	supply = function(pen: any, w: number, h: number, deep: number)
		local random = pen.random
		for row = 0, 2 do
			pen:box(w - 1.6, 0.3, 2.6, 0, 0.3 + row * 3, -deep + 1.8, "trim", { name = "Shelf" })
			local x = -w / 2 + 1.2
			while x < w / 2 - 2.6 do
				local bw = random:number(1.7, 2.9)
				if random:chance(0.88) then
					local look = random:pick({ "wall2", "wall", "accent", "metal", "wall2-" })
					pen:box(bw - 0.2, random:number(1.5, 2.3), 2, x + bw / 2, 0.6 + row * 3, -deep + 1.8, look, { name = "Box" })
					pen:box(bw - 0.7, 0.3, 0.1, x + bw / 2, 1.3 + row * 3, -deep + 2.84, "dark", PASS)
				end
				x += bw
			end
		end
		pen:box(w * 0.5, 2.9, 1.8, -w * 0.12, 0.3, -2.4, "wall2", { name = "Counter" })
		pen:box(w * 0.5 + 0.5, 0.3, 2.3, -w * 0.12, 3.2, -2.4, "trim", { name = "Counter" })
		pen:bar(1.6, 1.1, 0.2, -w * 0.22, 4.2, -2.5, "glow2", { rx = -14, pass = true, name = "Screen" })
	end,
}

Shells["shell-bay"] = {
	say = "A wall part with a wide opening and a room behind it, 12 studs deep: a workshop with a rover, a garden, beds of a doctor, or shelves.", size = { 16, 14, 18 }, folder = "Buildings", lazy = 0, air = true,
	options = options({ kind = "workshop, hydro, medical or supply (workshop)", text = "the name above", deep = "depth of the room (12)" }),
	make = function(pen: any, o: any)
		local w, h, deep = o.w or 16, o.h or 14, o.deep or 12
		around(pen, w, h, o, false)
		local ww, hh = w - 3, h - 4.8
		pen:at(0, 0, -0.3):wall(w, h - 3.6, 0.6, o.look or "wall", { { -ww / 2, ww / 2, 0, hh } })
		corners(pen, ww, hh, 2.4, 0.6, -0.3, o.look or "wall", true)
		frame(pen:at(0, 0, 0.7), ww, hh, 2.4, 1.1, 2.4, "trim", true)
		-- the room narrows a little to the back, so that neighbours in a ring do not touch
		pen:box(ww + 0.1, 0.32, deep, 0, 0.02, -deep / 2 - 0.6, "floor+", { name = "Floor" })
		pen:box(ww + 0.76, hh + 0.94, 0.6, 0, 0, -deep - 0.62, "wall2", { name = "Wall" })
		pen:box(ww + 0.8, 0.5, deep, 0, hh + 0.5, -deep / 2 - 0.6, "ceiling", { name = "Ceiling" })
		for _, s in { -1, 1 } do
			pen:box(0.5, hh + 0.55, deep - 0.06, s * (ww / 2 + 0.2), 0, -deep / 2 - 0.6, "wall-", { name = "Wall" })
		end
		local lamp = pen:box(ww * 0.6, 0.2, 1, 0, hh + 0.28, -deep * 0.5, "glow", { pass = true, name = "Light" })
		pen:light(lamp, "Point", { color = "FFF1DC", brightness = 1.6, range = 17 })
		BAY[o.kind or "workshop"](pen:at(0, 0, -0.6), ww, hh, deep)
		if o.text then
			local board = pen:bar(8, 1.3, 0.4, 0, hh + 2.05, 1.2, "accent", { name = "Sign" })
			pen:text(board, "Back", o.text, { color = "1B1D22", glow = 1, wide = 0.86, high = 0.72 })
		end
	end,
}

Shells["shell-corner"] = {
	say = "An inner corner of 90 degrees as a soft round, 8 studs to each side. Its two ends meet shell-wall parts.", size = { 9, 14, 9 }, folder = "Buildings", lazy = 0, air = true, options = { h = "height (14)", look = "look of the shell (wall)", r = "radius (8)" },
	make = function(pen: any, o: any)
		local r, h = o.r or 8, o.h or 14
		local n = 3
		for i = 0, n - 1 do -- the pen stands in the corner; the round lies towards +x +z
			local a = 90 * (i + 0.5) / n
			local p = pen:at(r, 0, r, 90 - a):at(0, 0, -r)
			local w = 2 * r * tan(rad(90 / n / 2)) + 0.1
			shell(p, w, h, (o.look or "wall") .. "-", 1, 4, 0.6, 0)
			shell(p, w, h, o.look or "wall", 4, 9, 0.6, 0)
			p:box(w * 0.7, 0.16, 0.6, 0, h - 0.62, 3.2, "glow", { pass = true, name = "Light" })
		end
	end,
}

Shells["shell-pillar"] = {
	say = "A round pillar that grows out of the floor and opens into the ceiling, with a line of light.", size = { 7, 20, 7 }, folder = "Buildings", stem = 2, options = { h = "height (20)", r = "radius (1.6)", look = "look (wall)", light = "true: the line throws light" },
	make = function(pen: any, o: any)
		local h, r, look = o.h or 20, o.r or 1.6, o.look or "wall"
		Solid.lathe(pen, { { r * 2, 0 }, { r * 1.35, 0.5 }, { r, 1.8 }, { r, h - 4 }, { r * 1.4, h - 2 }, { r * 2.2, h - 0.6 }, { r * 2.8, h } }, 10, look, 0.4)
		pen:pole(0.5, r * 2.5, 0, h * 0.3, 0, "trim")
		pen:pole(0.3, r * 2.6, 0, h * 0.3 + 0.6, 0, "accent", PASS)
		local line = pen:pole(0.26, r * 2.9, 0, h - 1.9, 0, "glow", { pass = true, name = "Light" })
		if o.light then
			pen:light(line, "Point", { color = "EAF4FF", brightness = 1, range = 18 })
		end
	end,
}

Shells["low-wall"] = {
	say = "A chest high wall with a round top that leads the way; with plants in it, if you like.", size = { 12, 3.6, 2.4 }, folder = "Props", lazy = 0,
	options = { w = "width (12)", plants = "true: a trough with plants on top", look = "look (wall)", stripe = "true: a line of colour" },
	make = function(pen: any, o: any)
		local w, look = o.w or 12, o.look or "wall"
		pen:box(w, 0.6, 2.4, 0, 0, 0, "trim")
		pen:box(w - 0.04, 2.6, 1.5, 0, 0.5, 0, look, { name = "Wall" })
		pen:bar(w - 0.1, 0.5, 1.9, 0, 0.95, 0, look .. "-")
		if o.plants then
			local random = pen.random
			pen:box(w, 0.7, 2.6, 0, 2.7, 0, "trim", { name = "Trough" })
			local n = max(3, floor(w / 2))
			for i = 0, n - 1 do
				local k = random:number(1.5, 2.3)
				pen:form("clump", k * 1.15, k, k, -w / 2 + (i + 0.5) * w / n, 3.2 + k * 0.38, random:number(-0.2, 0.2), if i % 3 == 1 then "leaf2~" else "leaf~", { ry = random:number(0, 360), pass = true, shape = i % 2 + 1, name = "Plant" })
			end
		else
			pen:roll(w, 1.7, 0, 3, 0, look, { name = "Wall" })
		end
		if o.stripe then
			for _, s in { -1, 1 } do
				pen:bar(w - 0.6, 0.3, 0.1, 0, 2, s * 0.77, "accent", PASS)
			end
		end
	end,
}

Shells["light-ring"] = {
	say = "A large ring of light that hangs under a ceiling. Give y.", size = { 48, 3, 48 }, folder = "Lights", air = true, pass = true, options = { r = "radius (24)", n = "pieces (20)", look = "look of the light (glow)", lights = "how many of its pieces throw light (8)", range = "how far (42)" },
	make = function(pen: any, o: any)
		local r, n = o.r or 24, o.n or 20
		local w = 2 * r * tan(rad(180 / n))
		local lights = o.lights or 8
		for i = 0, n - 1 do
			local p = pen:at(0, 0, 0, i * 360 / n):at(0, 0, r)
			p:bar(w + 0.5, 1.8, 2.6, 0, 0.6, 0, "wall", { name = "Ring" })
			p:bar(w + 0.2, 0.7, 3.2, 0, 1.5, 0.2, "trim", { name = "Ring" })
			local lamp = p:bar(w + 0.1, 0.5, 1.7, 0, -0.44, 0, o.look or "glow", { pass = true, name = "Light" })
			if floor(i * lights / n) ~= floor((i - 1) * lights / n) then
				p:light(lamp, "Point", { color = "F2F6FF", brightness = 0.8, range = o.range or 42 })
			end
		end
	end,
}

Shells["ring-roof"] = {
	say = "A roof that climbs from a ring of walls to a smaller ring, with ribs; the middle stays open to the stars. Give y of the wall heads.", size = { 108, 14, 108 }, folder = "Buildings", air = true,
	options = { r = "radius at the walls (52)", inner = "radius of the opening (24)", up = "how much it climbs (12)", n = "sides (20)", glass = "false: no glass over the opening", look = "look (ceiling)" },
	make = function(pen: any, o: any)
		local r, inner, up, n = o.r or 52, o.inner or 24, o.up or 12, o.n or 20
		Solid.lathe(pen, { { r / cos(rad(180 / n)), 0 }, { inner / cos(rad(180 / n)), up } }, n, o.look or "ceiling", 0.6, 1, { name = "Roof" })
		for i = 0, n - 1 do
			local a = (i + 0.5) * 2 * math.pi / n
			local s, c = sin(a), cos(a)
			local k = 1 / cos(rad(180 / n))
			pen:beam({ s * r * k, -0.3, c * r * k }, { s * inner * k, up - 0.3, c * inner * k }, 1.4, 1.3, "trim", { name = "Rib", more = 0.6 })
		end
		if o.glass ~= false then
			pen:pole(0.3, inner * 2, 0, up + 0.8, 0, "glass", { name = "Glass", CastShadow = false })
		end
	end,
}

Shells["deck-line"] = {
	say = "A thin line sunk into a floor, along z.", size = { 0.4, 0.1, 14 }, folder = "Ground", pass = true, options = { long = "how long (14)", look = "look (path-)", wide = "how wide (0.3)" },
	make = function(pen: any, o: any)
		pen:box(o.wide or 0.3, 0.06, o.long or 14, 0, 0, 0, o.look or "path-", { pass = true, CastShadow = false, name = "Line" })
	end,
}

-- ----------------------------------------------------------------------------------------------- things

Shells["garden-tree"] = {
	say = "A broad tree in a round trough with a bench around it: the green heart of a station.", size = { 30, 32, 30 }, folder = "Plants", stem = 11, lazy = 40, options = { high = "height of the tree (26)", r = "radius of the trough (9)", leaf = "look of the leaves (leaf)" },
	make = function(pen: any, o: any)
		local random = pen.random
		local high, r, leaf = o.high or 26, o.r or 9, o.leaf or "leaf"
		Solid.drum(pen, r + 2.6, 1.6, 0, 0, 0, "wall2", 16)
		Solid.lathe(pen, { { r + 0.7, 1.5 }, { r + 0.2, 2.4 }, { r + 0.5, 3.6 } }, 16, "wall", 0.8)
		pen:pole(0.24, (r + 0.4) * 2, 0, 1.7, 0, "accent", PASS)
		pen:pole(1, r * 2 - 0.6, 0, 2.5, 0, "soil")
		for i = 0, 7 do -- low plants at the rim
			local a = i * 45 + random:number(-12, 12)
			local k = random:number(1.8, 3)
			pen:form("clump", k * 1.2, k * 0.9, k, sin(rad(a)) * (r - 2), 3.4 + k * 0.3, cos(rad(a)) * (r - 2), if i % 3 == 0 then "leaf2~" else leaf .. "~", { ry = random:number(0, 360), pass = true, shape = i % 2 + 1, name = "Plant" })
		end
		local trunk = { { 0, 2.6, 0 }, { 0.8, high * 0.34, 0.4 }, { -0.4, high * 0.56, 0 } }
		for i = 1, 2 do
			for q = 0, 1 do
				pen:beam(trunk[i], trunk[i + 1], 3 - i * 0.6, 3 - i * 0.6, "trunk", { more = 0.8 + q * 0.1, rx = q * 45, name = "Trunk" })
			end
		end
		for i = 0, 4 do
			pen:at(0, 2.4, 0, i * 72):beam({ 0, 2.2, 0.6 }, { 0, 0.2, 2.8 }, 1.3, 1.1, "trunk", { name = "Root" })
		end
		for i = 0, 3 do
			local a = rad(i * 90 + 30)
			pen:beam({ 0.6, high * 0.36, 0.3 }, { sin(a) * high * 0.26, high * 0.62, cos(a) * high * 0.26 }, 1.1, 1, "trunk", { more = 0.5, name = "Branch" })
		end
		for i = 1, 11 do
			local a, far, y, s, look
			if i <= 7 then
				a, far, y, s, look = i * 360 / 7, high * 0.29, high * (0.6 + (i % 2) * 0.05), random:number(0.38, 0.44) * high, if i % 2 == 0 then leaf else leaf .. "-"
			else
				a, far, y, s, look = i * 137, if i == 11 then 0.4 else high * 0.14, high * (0.74 + (i - 7) * 0.026), random:number(0.34, 0.4) * high, leaf .. "+"
			end
			pen:form("clump", s, s * 0.66, s * 0.94, sin(rad(a)) * far, y, cos(rad(a)) * far, look, { ry = random:number(0, 360), pass = true, name = "Leaves", shape = i % 2 + 1 })
		end
	end,
}

Shells.rover = {
	say = "A small rover with six wheels, a round cabin and a dish.", size = { 6.4, 7, 9 }, folder = "Props", flat = 4, lazy = 10, options = { look = "look of the body (wall)" },
	make = function(pen: any, o: any)
		local look = o.look or "wall"
		for _, s in { -1, 1 } do
			for i = -1, 1 do
				pen:roll(1, 2.2, s * 2.5, 1.1, i * 2.8, "dark", { name = "Wheel" })
				pen:roll(1.1, 1, s * 2.5, 1.1, i * 2.8, "accent", { pass = true, name = "Wheel" })
			end
			pen:bar(0.6, 0.7, 7.4, s * 1.9, 1.9, 0, "trim")
			pen:bar(1.2, 0.3, 8, s * 2.4, 2.5, 0, look, { name = "Fender" })
		end
		pen:bar(3.6, 1.7, 8, 0, 2.8, 0, look, { name = "Body" })
		pen:bar(3.7, 0.5, 8.1, 0, 2.6, 0, "accent", PASS)
		pen:egg(4, 3.6, 4.4, 0, 4.1, 1.4, "pane", { name = "Cabin" })
		pen:bar(3.8, 0.5, 4, 0, 5.6, 0.9, look, { rx = 6 })
		pen:box(3.2, 1.6, 2.8, 0, 3.6, -2.4, "wall2", { name = "Box" })
		pen:pole(1.8, 0.3, 1, 5.2, -2.6, "metal", PASS)
		pen:pole(0.3, 2, 1, 7, -2.6, look, { rx = 30, pass = true, name = "Dish" })
		for _, s in { -1, 1 } do
			pen:bar(0.7, 0.5, 0.2, s * 1.2, 2.9, 4.06, "glow", { pass = true, name = "Lamp" })
		end
	end,
}

Shells["service-bot"] = {
	say = "A round little robot that carries a tray or sweeps the deck.", size = { 2.6, 4, 2.6 }, folder = "Props", stem = 1.4, lazy = 40, options = { tray = "true: a tray with two cups", look = "look of the body (wall)" },
	make = function(pen: any, o: any)
		local look = o.look or "wall"
		pen:pole(0.6, 2.4, 0, 0, 0, "dark")
		pen:egg(2.5, 2.7, 2.5, 0, 1.7, 0, look, { name = "Body" })
		pen:pole(0.3, 2.54, 0, 1.5, 0, "accent", PASS)
		local head = pen:at(0, 3.3, 0, pen.random:number(-30, 30))
		head:egg(1.9, 1.4, 1.8, 0, 0, 0, look, { pass = true, name = "Head" })
		head:egg(1.5, 0.8, 0.6, 0, 0.05, 0.68, "dark", { pass = true, name = "Face" })
		for _, s in { -1, 1 } do
			head:egg(0.26, 0.34, 0.14, s * 0.32, 0.08, 0.96, "glow2", { pass = true, name = "Eye" })
		end
		head:pole(0.7, 0.14, 0.4, 0.5, -0.2, "metal", PASS)
		head:dot(0.34, 0.4, 1.3, -0.2, "accent", PASS)
		if o.tray then
			pen:pole(0.16, 2.2, 0, 2.4, 1.7, "metal", { pass = true, name = "Tray" })
			for _, s in { -1, 1 } do
				pen:tube({ s * 0.9, 1.9, 0.6 }, { s * 0.6, 2.4, 1.5 }, 0.26, "metal", PASS)
				pen:pole(0.6, 0.5, s * 0.45, 2.56, 1.7, "accent", { pass = true, name = "Cup" })
			end
		end
	end,
}

return Shells

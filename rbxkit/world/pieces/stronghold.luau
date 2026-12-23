--!strict
-- @part world/pieces/stronghold | a round tower with a tiled cone, a gatehouse, a wall with teeth, a giant stone knight, and the castle around the knight | needs world/pen, world/solid

local Solid = require("../base/solid") :: any
local Timber = require("./timber") :: any

local Hold: { [string]: any } = {}

local rad, cos, sin, pi, abs, max, floor, sqrt = math.rad, math.cos, math.sin, math.pi, math.abs, math.max, math.floor, math.sqrt
local PASS = { pass = true }

Hold["round-tower"] = {
	say = "A round tower of stone with a crown of corbels and a cone of tiles.", size = { 18, 45, 18 }, folder = "Buildings", flat = 6,
	options = { r = "radius (6)", high = "height of the wall (24)", cap = "height of the roof (16); false for teeth", flag = "true for a pennant", corners = "corners (8)", plain = "true: fewer parts" },
	make = function(pen: any, o: any)
		local random = pen.random
		local r, high, n = o.r or 6, o.high or 24, o.corners or 8
		Solid.drum(pen, r + 1.2, 7, 0, -4, 0, "base", n)
		Solid.drum(pen, r, high, 0, 0, 0, "stone", n)
		Solid.drum(pen, r + 0.5, 0.9, 0, high * 0.52, 0, "base", n)
		local face = r * cos(pi / n)
		if not o.plain then
			for _ = 1, 4 do
				pen:at(0, 0, 0, random:whole(0, n - 1) * 360 / n):box(random:number(1.6, 2.6), random:number(1, 1.5), random:number(0.5, 0.7), 0, random:number(3, high - 5), face - 0.1, "stone~", PASS)
			end
			for i = 0, n - 1 do
				pen:at(0, high - 1.8, 0, i * 360 / n):box(1.1, 2.2, 1.6, 0, 0, r + 0.4, "base", PASS)
			end
		end
		Solid.drum(pen, r + 1.6, 3.6, 0, high, 0, "stone", n)
		Solid.drum(pen, r + 2, 0.8, 0, high + 3.6, 0, "base", n)
		for i, y in { high * 0.26, high * 0.68 } do
			local q = pen:at(0, y, 0, (i - 1) * 360 / n)
			q:box(1.9, 4.6, 0.66, 0, -0.3, face + 0.05, "base", PASS)
			q:box(1, 3.8, 0.86, 0, 0.1, face + 0.1, if i == 2 then "window" else "dark", PASS)
		end
		if o.cap ~= false then
			local e, cap, y = r + 2.9, o.cap or 16, high + 4.6
			Solid.lathe(pen:at(0, y, 0), { { e, -0.6 }, { e * 0.52, cap * 0.38 }, { 0, cap } }, n, { "roof-", "roof" }, 0.4)
			pen:dot(1.2, 0, y + cap, 0, "gold", PASS)
			if o.flag then
				pen:box(0.35, 6, 0.35, 0, y + cap, 0, "dark", PASS)
				for i = 0, 2 do
					pen:bar(2, 2.4 - i * 0.6, 0.2, 1.1 + i * 1.8, y + cap + 4.6 + sin(i * 1.2) * 0.3, sin(i * 1.4) * 0.4, "cloth", { ry = cos(i * 1.4) * 16, pass = true, name = "Flag" })
				end
			end
		else
			for i = 0, n - 1, 2 do
				pen:at(0, high + 4.4, 0, i * 360 / n):box(r * 0.6, 2.4, 1.2, 0, 0, r + 1.2, "stone~")
			end
		end
	end,
}

Hold["curtain-wall"] = {
	say = "A straight wall with teeth and a wide foot. For a wall through points take castle-wall.", size = { 30, 14, 4.2 }, folder = "Buildings", flat = 4,
	options = { long = "how long (30)", high = "height of the walk (11)" },
	make = function(pen: any, o: any)
		local random = pen.random
		local long, high = o.long or 30, o.high or 11
		pen:box(long, high + 5, 3, 0, -5, 0, "stone")
		pen:box(long + 0.04, 1, 3.8, 0, high, 0, "base")
		pen:box(long + 0.04, 4.4, 4.2, 0, -4, 0, "base")
		local n = max(2, floor(long / 4))
		for i = 0, n - 1 do
			pen:box(long / n * 0.58, 2.2, 1.3, -long / 2 + (i + 0.5) * long / n, high + 1, 1.2, "stone~")
		end
		for _ = 1, floor(long / 9) do
			pen:box(random:number(1.8, 2.8), 1.2, random:number(0.45, 0.6), random:number(-long / 2 + 2, long / 2 - 2), random:number(1, high - 3), 1.45, "stone~", PASS)
		end
	end,
}

Hold["castle-gate"] = {
	say = "A gatehouse with an arched door between two buttresses.", size = { 16, 18, 9 }, folder = "Buildings", flat = 6, options = {},
	make = function(pen: any)
		pen:box(15, 19, 7, 0, -4, 0, "stone")
		pen:box(16.4, 1, 8.4, 0, 15, 0, "base")
		for i = 0, 3 do
			pen:box(2.2, 2.4, 1.4, -6 + i * 4, 16, 3.3, "stone~")
		end
		for _, s in { -1, 1 } do
			pen:box(2.6, 15, 2.4, s * 6.6, -4, 3.8, "base")
			pen:wedge(2.6, 3, 2.4, s * 6.6, 11, 3.8, "base", { ry = 180 })
		end
		Timber.parts.door(pen:at(0, 0, 3.55), 7, 11, { look = "base" })
		-- his mark: a ring with teeth, like the crown of a tower
		for i = 0, 3 do
			pen:bar(2.9, 0.62, 0.5 + i * 0.02, 0, 14.1, 3.9, "dark+", { rz = i * 45, pass = true })
		end
		pen:bar(1.2, 1.2, 0.8, 0, 14.1, 3.9, "base", { rz = 45, pass = true })
	end,
}

Hold["stone-knight"] = {
	say = "A knight as high as six houses, made of the same drums, corner stones and tiled roofs as a castle. He leans on his sword and looks down with two eyes like embers; four empty hooks hang on his belt.",
	size = { 63, 101, 41 }, folder = "Buildings", flat = 20, options = { bow = "how far the head is bowed (9 degrees)", eyes = "look of the eyes (flame)" },
	make = function(pen: any, o: any)
		local n = 10
		local body, dark, iron = "base--", "dark+", "dark"
		-- feet, legs with corner stones, knees
		for _, s in { -1, 1 } do
			local leg = pen:at(s * 10, 0, 0, s * 9)
			leg:box(12, 5, 17, 0, -2, 3, dark)
			leg:box(10.4, 3.4, 13, 0, 3, 2.4, body)
			leg:wedge(10.4, 3.4, 4, 0, 3, 10.9, body, { ry = 180 })
			Solid.lathe(leg, { { 6, 5 }, { 5, 10 }, { 6.2, 24 } }, 8, body, 1)
			Solid.drum(leg, 6.9, 1.6, 0, 6, 0, dark, 8)
			Solid.drum(leg, 7.2, 5, 0, 20, 0, dark, 8)
			leg:box(6, 7, 3, 0, 19, 6, "base~--")
			leg:bar(4.4, 4.4, 1.6, 0, 22.6, 7.3, dark, { rz = 45 })
			Solid.lathe(leg, { { 6.4, 25 }, { 7, 36 } }, 8, body, 1)
			for i = 0, 2 do
				leg:box(2.6, 2.4, 0.9 + i * 0.03, (i % 2 - 0.5) * 3, 9.4 + i * 2.7, 5, "base~--", PASS)
			end
		end
		-- a skirt of plates under the belt
		for i = 0, 9 do
			local p = pen:at(0, 42.5, 0, i * 36)
			local deep = 13.6 - 2.4 * abs(cos(rad(i * 36)))
			p:bar(8.7, 15, 1.5, 0, -6.4, deep + 1.2, if i % 2 == 0 then body else "base~--", { rx = -14 })
			p:bar(8.9, 1.4, 1.9, 0, -12.6, deep + 2.7, dark, { rx = -14 })
		end
		-- the belt, its buckle, four empty hooks as wide as a door
		for i = 0, 5 do
			pen:bar(15.4, 4.4 + i * 0.03, 22, 0, 43.4, 0, "door-", { ry = i * 30 })
		end
		pen:bar(8, 7, 1.6, 0, 43.4, 11.7, iron)
		pen:bar(4.6, 3.6, 1.8, 0, 43.4, 11.9, "door--")
		pen:bar(1.2, 3.8, 2.2, 0.6, 43.4, 12, "dark+")
		for _, a in { -58, -31, 31, 58 } do
			local h = pen:at(0, 41, 0, a)
			h:bar(3.2, 4.6, 0.9, 0, 1.4, 12.2, iron)
			for _, b in { { { 0, 0, 12.6 }, { 0, -4, 13.2 } }, { { 0, -4, 13.2 }, { 0, -5.6, 14.8 } }, { { 0, -5.6, 14.8 }, { 0, -4.4, 16.6 } } } do
				h:beam(b[1], b[2], 1.1, 1.3, iron, { more = 0.5, name = "Hook" })
			end
		end
		-- the body is a tower that grows wider to the shoulders
		Solid.lathe(pen, { { 11.6, 45 }, { 16.8, 62 }, { 15.2, 68 } }, n, body, 1.2, 0.74)
		Solid.lathe(pen, { { 15.4, 68 }, { 9.4, 71.5 } }, n, dark, 1.2, 0.74)
		for _, q in { { -7.6, 52, 1 }, { 6.4, 49, 0.9 }, { 8.2, 57, 1.1 }, { -5, 62.4, 1 }, { 1.6, 65.4, 0.9 } } do
			pen:bar(4.4 * q[3], 2.6 * q[3], 1.2, q[1], q[2], 10.4 + (q[2] - 52) * 0.13 - abs(q[1]) * 0.28, "base~--", { rx = 14, ry = q[1] * 3.4, pass = true })
		end
		-- the shoulders are tower roofs, tiled like every roof here
		for _, s in { -1, 1 } do
			local p = pen:at(s * 18.6, 61, 0, 0, 0, -s * 20)
			Solid.drum(p, 8.6, 3, 0, 0, 0, dark, n)
			Solid.lathe(p, { { 10.6, 2.4 }, { 6, 7.4 }, { 0, 13.4 } }, n, { "roof-", "roof" }, 0.6)
			p:dot(2, 0, 13.6, 0, "gold")
		end
		-- arms: elbows out, both hands high on the hilt
		for _, s in { -1, 1 } do
			local a, e = { s * 20.6, 60, 1 }, { s * 25, 43.6, 7 }
			pen:beam(a, e, 7.4, 7.4, body, { more = 1 })
			pen:beam(a, e, 7.2, 7.2, "base~--", { more = 1.1, rx = 45 })
			local elbow = pen:at(e[1], e[2], e[3], s * -48)
			elbow:bar(9.4, 9, 9.4, 0, 0, 0, dark)
			elbow:bar(8.8, 9.2, 8.8, 0, 0, 0, dark, { ry = 45 })
			pen:beam(e, { s * 6.4, 51.4, 18.4 }, 6.4, 6.4, body)
			pen:beam({ s * 15, 47.6, 13.2 }, { s * 7.4, 51, 17.8 }, 8.4, 8.4, dark)
			local fist = pen:at(s * 3.2, 52.6, 20.4, s * -30)
			fist:bar(6.6, 6, 5.4, 0, 0, 0, "base~--")
			for i = 0, 3 do
				fist:bar(1.5, 5.4, 1.6, -2.5 + i * 1.66, -0.6, 3.1, dark)
			end
		end
		-- the sword stands in the ground before him
		local w = pen:at(0, 0, 20.4)
		w:bar(4.6, 4.6, 4.6, 0, 59, 0, iron, { ry = 45 })
		w:box(2.4, 14, 2.4, 0, 43, 0, "door-")
		w:box(21, 3.2, 3.6, 0, 40.4, 0, iron)
		for _, s in { -1, 1 } do
			w:bar(3.6, 5, 4.2, s * 10.4, 41.8, 0, "dark+", { rz = s * 14 })
			w:wedge(1.5, 5, 3.7, s * 1.85, -1, 0, "metal+", { ry = s * -90, rz = 180 })
		end
		w:box(7.4, 37, 1.5, 0, 4, 0, "metal++", { name = "Blade" })
		w:box(2, 35, 2, 0, 6, 0, "metal+", { name = "Blade" })
		-- the head: a great helm with a slit, two embers in it, and the roof of a tower as its crown
		local h = pen:at(0, 70, 1.6, 0, o.bow or 9)
		Solid.drum(h, 7, 3, 0, -1, 0, iron, n)
		Solid.drum(h, 9.8, 8, 0, 1, 0, body, n)
		Solid.lathe(h, { { 10.4, 13 }, { 10, 18.4 }, { 7.2, 22.6 }, { 0, 25 } }, n, { body, "base---", body }, 1.6)
		Solid.drum(h, 8, 4.4, 0, 8.8, 0, "dark-", n)
		for i = 2, n - 2 do -- closed at the back
			h:at(0, 8.6, 0, i * 36):box(6.8, 5, 1.6, 0, 0, 9, body)
		end
		for _, s in { -1, 1 } do
			h:bar(4, 2.4, 1, s * 3.9, 11, 8.3, o.eyes or "flame", { ry = s * 24, rz = s * -9, name = "Eye" })
			h:bar(9.2, 2.2, 2.2, s * 4.2, 14, 9.4, dark, { ry = s * 20, rz = s * -7 })
			for k = 0, 2 do
				h:bar(1, 2.4, 0.5, s * (3 + k * 1.7), 5.4, 9.6 - k * 0.5, "dark-", { ry = s * (12 + k * 7) })
			end
		end
		h:box(2.2, 16.4, 1.6, 0, 2, 10.1, dark)
		-- the crest: a great plume that sweeps back
		for i = 0, 6 do
			local a = 52 - i * 27
			h:at(0, 14 + 12.4 * cos(rad(a)), 12.4 * sin(rad(a)) - i * 0.5, 0, 180 - a):bar(4.2 - i * 0.2, 7.4, 7.4 - abs(i - 2.4) * 0.7, 0, 0, 0, if i % 2 == 0 then "cloth" else "cloth-", { pass = true, name = "Plume" })
		end
	end,
}

Hold["knight-castle"] = {
	say = "A castle for a hill top: ring wall, four towers, a gate, and a giant stone knight who stands in the yard.", size = { 77, 102, 51 }, folder = "Buildings", flat = 30,
	options = { knight = "false: a great tower stands in the yard instead", bow = "how far the head is bowed (9 degrees)", eyes = "look of the eyes (flame)" },
	make = function(pen: any, o: any)
		if o.knight == false then
			Hold["round-tower"].make(pen:at(0, 0, -8), { r = 13, high = 46, cap = 30, corners = 10, flag = true })
		else
			Hold["stone-knight"].make(pen:at(0, 1, -5), { bow = o.bow, eyes = o.eyes })
		end
		Hold["castle-gate"].make(pen:at(0, 0, 24))
		for _, s in { -1, 1 } do
			Hold["round-tower"].make(pen:at(s * 20, 0, 21, s * -14), { high = 21, cap = 15, plain = true })
			Hold["round-tower"].make(pen:at(s * 31, 0, -8, s * -40), { r = 5, high = 15, cap = 12, plain = true, corners = 6 })
			for _, run in { { 7.4, 23, 15, 22.5, 11 }, { 22.5, 16, 29.5, -3.5, 9.6 } } do
				local ax, az, bx, bz = run[1] * s, run[2], run[3] * s, run[4]
				if s < 0 then
					ax, az, bx, bz = bx, bz, ax, az
				end
				local dx, dz = bx - ax, bz - az
				Hold["curtain-wall"].make(pen:at((ax + bx) / 2, 0, (az + bz) / 2, math.deg(math.atan2(-dz, dx))), { long = sqrt(dx * dx + dz * dz), high = run[5] })
			end
		end
	end,
}

return Hold

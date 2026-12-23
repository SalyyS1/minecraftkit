--!strict
-- @part world/pieces/market | what stands in the square of a village: a bread stall, loaves, a slate, a tiled well, a pumpkin cart, a table, a lamp with an arm, signposts, garden beds, pennants, a pack tower, a potling | needs world/pen, world/solid

local Solid = require("../base/solid") :: any
local Timber = require("./timber") :: any

local Market: { [string]: any } = {}

local rad, sin, cos, floor, abs, sqrt = math.rad, math.sin, math.cos, math.floor, math.abs, math.sqrt
local PASS = { pass = true }
-- food has its own colours in every style
local CRUST, CUT, PUMPKIN = { "#BE7F3F", "#B4743A", "#C98C4B", "#D09A58" }, "#EBCB92", { "#D47A34", "#C96A2B", "#DE8B42" }
local COPPER = "#B8703F"

-- ----------------------------------------------------------------------------------------------- bread

-- kind: round (cut like a cross), long (three cuts), stick, bun
local function loaf(pen: any, kind: string, size: number?)
	local p = pen:sized(size or 1)
	local crust = pen.random:pick(CRUST)
	if kind == "round" then
		p:egg(1.75, 1.05, 1.6, 0, 0.5, 0, crust, { name = "Loaf", pass = true })
		for i = 0, 1 do
			p:bar(0.62, 0.1, 0.13, 0, 0.975 + i * 0.01, 0, CUT, { ry = i * 90 + 40, pass = true })
		end
	elseif kind == "stick" then
		p:egg(0.62, 3.6, 0.62, 0, 1.8, 0, crust, { name = "Loaf", pass = true })
		for i = 0, 2 do
			p:bar(0.4, 0.12, 0.1, 0.03, 1.5 + i * 0.62, 0.28, CUT, { rz = 28, pass = true })
		end
	elseif kind == "bun" then
		p:egg(1, 0.72, 0.95, 0, 0.34, 0, crust, { name = "Bun", pass = true })
	else
		p:egg(2.2, 1.02, 1.25, 0, 0.5, 0, crust, { name = "Loaf", pass = true })
		for i = -1, 1 do
			p:bar(0.15, 0.1, 0.54, i * 0.52, 0.965 - abs(i) * 0.105, 0, CUT, { ry = 24, rz = -i * 15, pass = true })
		end
	end
end

Market.loaf = {
	say = "One loaf of bread with cuts in its crust.", size = { 2.2, 1.1, 1.6 }, folder = "Props", stem = 0.8, lazy = 40, options = { kind = "round, long, stick or bun (long)" },
	make = function(pen: any, o: any)
		loaf(pen, o.kind or "long")
	end,
}

Market["bread-shelf"] = {
	say = "A shelf with twenty places for twenty loaves, and a board on top.", size = { 9.6, 10, 3 }, folder = "Props", flat = 4, options = { gone = "numbers of the empty places, { 12 }", text = "the words on the board (Fresh Bread)" },
	make = function(given: any, o: any)
		local random = given.random
		local gone: { [number]: boolean } = {}
		for _, n in o.gone or {} do
			gone[n] = true
		end
		local pen = given:at(0, 0, 0, 0, -3)
		for _, s in { -1, 1 } do
			pen:box(0.6, 7.7, 2.2, s * 4.35, 0, 0, "frame")
			pen:box(0.8, 0.6, 2.7, s * 4.35, 0, 0.1, "frame-")
		end
		pen:box(8.2, 7.2, 0.25, 0, 0.4, -0.9, "wood-")
		for row = 0, 3 do
			local s = pen:at(0, 0.75 + row * 1.68, 0, 0, 5)
			s:box(8.2, 0.26, 2.2, 0, 0, 0, "plank~")
			s:box(8.2, 0.42, 0.2, 0, 0.06, 1.12, "frame+", PASS)
			for i = 0, 4 do
				local at = s:at(-3.24 + i * 1.62, 0.26, 0.05, random:number(-12, 12))
				if gone[row * 5 + i + 1] then
					for _ = 1, 3 do -- crumbs
						at:dot(0.16, random:number(-0.4, 0.4), 0.06, random:number(-0.4, 0.6), CRUST[1], PASS)
					end
				elseif (row + i) % 3 == 1 then
					loaf(at:at(0, 0, 0, 78), "long", 0.78)
				else
					loaf(at, "round", 0.8)
				end
			end
		end
		pen:box(9.6, 0.4, 3, 0, 7.6, 0.1, "roof")
		Timber.parts.board(pen:at(0, 9.1, 0.4, 0, -4), o.text or "Fresh Bread", 6.6, 1.5, { wide = 0.88, high = 0.86 })
		for _, s in { -1, 1 } do
			pen:box(0.4, 1.4, 0.4, s * 2.8, 7.7, 0.1, "frame")
		end
	end,
}

Market["bread-tub"] = {
	say = "A tub with long loaves that stand in it.", size = { 2.8, 4.6, 2.8 }, folder = "Props", stem = 1.4, lazy = 40, options = {},
	make = function(pen: any)
		pen:form("tub", 2.7, 1.9, 2.7, 0, 0.95, 0, "wood+")
		for i, q in { { -0.45, 0.25, 9 }, { 0.42, 0.2, -11 }, { 0, -0.45, 2 }, { 0.05, 0.5, -3 } } do
			loaf(pen:at(q[1], 0.95 + i % 2 * 0.3, q[2], i * 50, (i % 3 - 1) * 7, q[3]), "stick", 0.92)
		end
	end,
}

Market.slate = {
	say = "A slate with chalk letters that leans on its stand.", size = { 3.5, 4.2, 2.6 }, folder = "Props", stem = 1.6, lazy = 12, options = { text = "what stands on it" },
	make = function(pen: any, o: any)
		local s = pen:at(0, 0, 0, 0, -13)
		local b = s:box(2.9, 3.3, 0.25, 0, 0.35, 0, "dark", { name = "Sign" })
		for _, x in { -1.55, 1.55 } do
			s:box(0.34, 4.1, 0.46, x, 0, 0, "plank")
		end
		for _, y in { 0.2, 3.5 } do
			s:box(3.3, 0.34, 0.44, 0, y, 0, "plank")
		end
		pen:beam({ 0, 3.4, -0.9 }, { 0, 0.1, -2.1 }, 0.26, 0.3, "plank-")
		s:text(b, "Back", o.text or "today\nwarm soup", { font = "PatrickHand", wide = 0.86, high = 0.82, color = "#F1EBDC" })
	end,
}

Market["flour-sack"] = {
	say = "One full sack; open, one sees the flour.", size = { 2.5, 2.9, 2.2 }, folder = "Props", stem = 1.2, lazy = 60, options = { open = "true: one sees the flour" },
	make = function(pen: any, o: any)
		pen:egg(2.5, 2.2, 2.2, 0, 0.95, 0, "rope~", { name = "Sack" })
		pen:egg(1.7, 1.9, 1.5, 0.05, 1.7, 0, "rope", PASS)
		if o.open then
			pen:pole(0.35, 1.15, 0.05, 2.35, 0, "rope-", PASS)
			pen:egg(1, 0.4, 1, 0.05, 2.72, 0, "white", PASS)
		else
			pen:pole(0.3, 0.75, 0.05, 2.4, 0, "rope-", PASS)
		end
	end,
}

local function tray(pen: any, w: number, d: number)
	pen:box(w, 0.2, d, 0, 0, 0, "plank-")
	for _, s in { -1, 1 } do
		pen:box(w + 0.2, 0.55, 0.2, 0, 0, s * d / 2, "plank")
		pen:box(0.2, 0.53, d, s * w / 2, 0, 0, "plank")
	end
end

Market["bread-stall"] = {
	say = "A baker's stall: a striped awning with a scalloped edge, a counter with trays of bread, a lantern.", size = { 13, 12, 10 }, folder = "Props", flat = 6,
	options = { cloth = "two looks for the stripes { \"cloth\", \"cloth2\" }", light = "false: a lantern without light" },
	make = function(pen: any, o: any)
		local random = pen.random
		local cloth = o.cloth or { "cloth", "cloth2" }
		local fz, bz, fy, by = 4.1, -4.1, 8.9, 11.4
		for _, x in { -5.6, 5.6 } do
			pen:box(0.85, fy, 0.85, x, 0, fz, "frame")
			pen:box(0.85, by, 0.85, x, 0, bz, "frame")
			pen:box(1.3, 0.8, 1.3, x, 0, fz, "base")
			pen:box(1.3, 0.8, 1.3, x, 0, bz, "base")
			pen:beam({ x, fy - 0.5, fz }, { x, by - 0.5, bz }, 0.7, 0.6, "frame")
			pen:beam({ x, 6.6, fz }, { x - (if x > 0 then 1 else -1) * 1.9, fy - 0.5, fz }, 0.5, 0.5, "frame-", PASS)
		end
		pen:box(12.4, 0.75, 0.7, 0, fy - 0.75, fz, "frame")
		pen:box(12.4, 0.75, 0.7, 0, by - 0.75, bz, "frame")
		-- the cloth: nine stripes that sag a little between the two beams and end in round scallops
		local n, w = 9, 1.46
		for i = 1, n do
			local x, look = (i - (n + 1) / 2) * w, cloth[(i - 1) % 2 + 1]
			local hang = 0.34 * (1 - ((i - 5) / 4) ^ 2)
			local mid = { x, (fy + by) / 2 - 0.05, 0 }
			local named = { more = 0.05, name = "Awning" }
			pen:beam({ x, by + 0.35, bz - 0.7 }, mid, 0.2, w, look, named)
			pen:beam(mid, { x, fy + 0.35 - hang * 0.4, fz + 0.9 }, 0.2, w, look, named)
			pen:bar(w, 1, 0.2, x, fy - 0.12 - hang * 0.4, fz + 0.92, look, { name = "Awning" })
			pen:roll(0.19, w, x, fy - 0.62 - hang * 0.4, fz + 0.92, look, { ry = 90, name = "Awning", pass = true })
		end
		-- the counter
		for i = 0, 2 do
			pen:box(10.6, 0.42, 1.06, 0, 3.3, 1.2 + i * 1.1, "plank~")
		end
		for i = 0, 6 do
			pen:box(1.44, 3.1, 0.35, -4.56 + i * 1.52, 0.2, 3.1, "wood~", { rz = random:number(-1, 1) })
		end
		for _, s in { -1, 1 } do
			pen:box(0.35, 3.1, 2.4, s * 5.1, 0.2, 1.9, "wood-")
		end
		pen:box(10.9, 0.5, 0.5, 0, 2.6, 3.3, "frame")
		-- three trays: long loaves, buns, and one that is nearly sold out
		local t1, t2, t3 = pen:at(-3.4, 3.72, 2.3, 3), pen:at(0.1, 3.72, 2.35, -3), pen:at(3.5, 3.72, 2.25, 5)
		for _, t in { t1, t2, t3 } do
			tray(t, 3, 2.3)
		end
		for i = 0, 2 do
			loaf(t1:at(-0.92 + i * 0.92, 0.18, 0, 86 + random:number(-5, 5)), "long", 0.8)
		end
		loaf(t1:at(-0.4, 0.86, 0.05, 80), "long", 0.76)
		for i = 0, 5 do
			loaf(t2:at(-0.95 + (i % 3) * 0.95, 0.18, -0.5 + floor(i / 3), random:number(0, 90)), "bun", 0.98)
		end
		loaf(t2:at(-0.6, 0.76, 0.1, 30), "bun", 0.95)
		loaf(t3:at(-0.7, 0.18, -0.2, 24), "round", 0.86)
		for _ = 1, 4 do
			t3:dot(0.17, random:number(0.1, 1.1), 0.27, random:number(-0.7, 0.8), CRUST[2], PASS)
		end
		-- a shelf behind the baker, and a step, for a baker is not always tall
		pen:box(11, 0.3, 1.5, 0, 6.4, bz + 0.2, "plank")
		for _, x in { -4, 0, 4 } do
			pen:box(0.35, 0.9, 1.2, x, 5.5, bz + 0.2, "frame")
		end
		for _, q in { { -4.2, "round" }, { -2.2, "long" }, { 3.6, "round" } } :: { any } do
			loaf(pen:at(q[1], 6.7, bz + 0.2, 10), q[2], 0.9)
		end
		pen:box(3.6, 1.3, 2.2, 0, 0, -0.4, "wood", { name = "Step" })
		pen:form("jar", 1.1, 1.4, 1, 0.4, 7.4, bz + 0.2, "accent2")
		pen:form("jar", 1, 1.2, 0.9, 1.7, 7.3, bz + 0.2, "cloth2", { ry = 70 })
		Timber.parts.lantern(pen:at(-3.9, fy - 0.75, 3.2, 10), { range = 15, brightness = 0.8, drop = 0.45, light = o.light })
	end,
}

-- ----------------------------------------------------------------------------------------------- square

Market["arm-lamp"] = {
	say = "A post of old timber with an arm and an iron lantern on a chain.", size = { 6, 12, 3 }, folder = "Lights", stem = 1, lazy = 20,
	options = { range = "how far it shines (20)", brightness = "how bright (0.8)", light = "false: glows without a light" },
	make = function(pen: any, o: any)
		local random = pen.random
		local p = pen:at(0, 0, 0, 0, random:number(-1, 1), random:number(-1.6, 0.6))
		p:form("hewn", 2.1, 1.5, 2.1, 0, 0.15, 0, "base", { ry = 8 })
		p:box(1.15, 11, 1.15, 0, 0, 0, "frame", { ry = 2 })
		p:box(1.4, 0.4, 1.4, 0, 9.1, 0, "dark+", { ry = 2, pass = true })
		p:beam({ -1.1, 10.2, 0 }, { 4.3, 10.35, 0 }, 0.85, 0.85, "frame")
		Solid.bent(p, { 0.4, 6.9, 0 }, { 3, 9.9, 0 }, 0.45, { 0.7, -0.7, 0 }, 0.65, 0.6, "frame-")
		p:pyramid(1.7, 0.7, 1.7, 0, 11, 0, "roof-", { ry = 2 })
		Timber.parts.lantern(p:at(3.5, 9.95, 0, 12), { range = o.range or 20, brightness = o.brightness or 0.8, drop = 1.3, light = o.light })
	end,
}

Market["tiled-well"] = {
	say = "A round well of hewn stones with a tiled roof, a winch and a bucket.", size = { 9, 11, 9 }, folder = "Props", flat = 4, lazy = 30, options = {},
	make = function(pen: any)
		for i = 0, 9 do
			for row = 0, 2 do
				pen:at(0, 0, 0, (i + row % 2 * 0.5) * 36):form("hewn", 1.35, 2.3, 1.05, 0, row + 0.5, 3.2, "stone~", { rz = 90 })
			end
		end
		pen:pole(0.2, 5.6, 0, 1.6, 0, "accent2-", { name = "Water" })
		for _, s in { -1, 1 } do
			pen:box(0.8, 7.2, 0.8, s * 3.5, 0, 0, "frame")
			Solid.bent(pen, { s * 3.5, 5, 0 }, { s * 1.6, 7, 0 }, 0.3, { s * 0.6, 0.6, 0 }, 0.5, 0.5, "frame-")
		end
		pen:roll(6.6, 0.75, 0, 5.4, 0, "wood")
		pen:roll(1.8, 1.05, 0, 5.4, 0, "rope", PASS)
		pen:box(0.35, 1.6, 0.35, 4.2, 5.2, 0, "dark+")
		pen:roll(1.2, 0.35, 4.8, 6.7, 0, "wood", PASS)
		pen:box(0.14, 2, 0.14, 0, 3.3, 0.45, "rope", PASS)
		pen:form("tub", 1.3, 1.5, 1.3, 0, 2.7, 0.45, "wood", { name = "Bucket" })
		Solid.tiles(pen:at(0, 7.2, 0), 7.4, 5, { rise = 3.6, over = 1.5, side = 1.2, sag = 0.4, rows = 4, tile = 2.6, slices = 2, frame = false, rafters = false, boards = 2, caps = 3 })
	end,
}

Market["arrow-post"] = {
	say = "A signpost with a hat of tiles; each arm is an arrow with words.", size = { 8, 11, 3 }, folder = "Props", stem = 1.1,
	options = { arms = "{ { words, turn, 1 or -1 (points right or left) } ... }", to = "{ { words, x, z } ... }: arms that point at real places" },
	make = function(pen: any, o: any)
		pen:box(1.2, 10.4, 1.2, 0, -0.5, 0, "frame", { ry = 4 })
		pen:pyramid(2.2, 1.2, 2.2, 0, 9.9, 0, "roof-", { ry = 4 })
		local arms = o.arms
		if not arms and o.to then
			arms = {}
			local px, _, pz = pen:point(0, 0, 0)
			local ax, _, az = pen:point(1, 0, 0)
			for i, one in o.to do -- does the place lie on the side of the arrow's point or on the other?
				local side = (one[2] - px) * (ax - px) + (one[3] - pz) * (az - pz)
				arms[i] = { one[1], ({ 6, -8, 14, 4 })[(i - 1) % 4 + 1], if side >= 0 then 1 else -1 }
			end
		end
		for i, a in arms or { { "Village", 6, 1 }, { "Castle", -8, -1 } } do
			local s = a[3] or 1
			local p = pen:at(0, 9.2 - i * 1.95, 0.72, a[2] or 0, 0, s * (i - 2) * 1.5)
			local b = p:box(5.6, 1.5, 0.4, s * 1.5, 0, 0, "wood+", { name = "Sign" })
			p:bar(1.06, 1.06, 0.38, s * 4.3, 0.75, 0, "wood+", { rz = 45 }) -- the point is a square on its corner, half hidden in the board
			p:text(b, "Back", a[1], { wide = 0.86, high = 0.84 })
			for _, x in { -0.2, 0.2 } do
				p:dot(0.2, x, 0.75 + x * 2, 0.22, "dark+", PASS)
			end
		end
	end,
}

local function pumpkin(pen: any, size: number?, simple: boolean?) -- round, with ribs and a bent stalk
	local p = pen:sized(size or 1)
	local look = pen.random:pick(PUMPKIN)
	for i = 0, if simple then 1 else 2 do
		p:egg(1.3 + (if simple then 0.2 else 0), 1.3 - i * 0.03, 1.95, 0, 0.62, 0, if i == 1 then look .. "+" else look, { ry = i * (if simple then 90 else 60), pass = true, name = "Pumpkin" })
	end
	p:beam({ 0, 1.15, 0 }, { 0.14, 1.62, 0.05 }, 0.26, 0.26, "leaf-", PASS)
end

Market.pumpkin = {
	say = "A pumpkin with ribs and a bent stalk.", size = { 2, 1.7, 2 }, folder = "Props", stem = 1, free = true, vary = 0.2, options = {},
	make = function(pen: any)
		pumpkin(pen, 1)
	end,
}

Market["pumpkin-patch"] = {
	say = "Three rows of pumpkins of all sizes in dark soil, with a scarecrow that wears one as its head.", size = { 25, 7, 14 }, folder = "Props", flat = 5, lazy = 6, options = {},
	make = function(pen: any)
		local random = pen.random
		for i = -1, 1 do
			pen:box(25, 0.8, 2.6, 0, -0.45, i * 5, "soil", { ry = random:number(-0.6, 0.6) })
		end
		for i, q in { { -10, -5, 1.1 }, { -4.4, -5.2, 1.35 }, { 5.4, -4.8, 1 }, { 10.4, -5, 1.25 }, { -7, 0.2, 1.3 }, { 1.4, 0, 1.1 }, { 8, 0.1, 1.45 }, { -10.6, 5, 1.2 }, { -1.6, 5.1, 1.4 }, { 5.6, 4.8, 1 } } do
			pumpkin(pen:at(q[1], 0.25, q[2], i * 50), q[3], i % 2 == 0)
			if i % 2 == 0 then
				pen:form("clump", 2.4, 0.9, 2.2, q[1] + 1.9, 0.6, q[2], "leaf~", { ry = i * 40, pass = true, shape = 2 })
			end
		end
		local s = pen:at(-5.6, 0, 2.5, 0, 0, 4)
		s:box(0.45, 6.6, 0.45, 0, -0.4, 0, "frame")
		s:bar(5, 0.4, 0.4, 0, 4.4, 0, "frame", { rz = -9 })
		s:bar(2, 2.5, 0.9, 0, 3.7, 0, "rope")
		pumpkin(s:at(0, 5.6, 0, 20), 0.95)
	end,
}

Market["pumpkin-cart"] = {
	say = "A handcart full of pumpkins.", size = { 7, 6, 12 }, folder = "Props", flat = 4, lazy = 20, options = { load = "pumpkins or none" },
	make = function(pen: any, o: any)
		local random = pen.random
		local p = pen:at(0, 0, 0, 0, 4)
		for i = 0, 3 do
			p:box(1.14, 0.35, 6.6, -1.8 + i * 1.2, 2.3, 0, "plank~")
		end
		for _, s in { -1, 1 } do
			for k = 0, 1 do
				p:box(0.3, 0.86, 6.8, s * 2.45, 2.5 + k * 0.92, 0, "wood~", { rz = -s * 6 })
			end
			p:beam({ s * 1.7, 2.5, 3.2 }, { s * 1.5, 3.1, 7.6 }, 0.45, 0.45, "frame")
			for _, z in { -3, 0, 3 } do
				p:box(0.4, 2.1, 0.4, s * 2.7, 2.3, z, "frame", { rz = -s * 6 })
			end
			p:box(4.8, 1.7, 0.3, 0, 2.5, s * 3.4, "wood")
			local w = pen:at(s * 3.3, 2.1, -0.4)
			for i = 0, 7 do
				w:bar(0.45, 0.5, 1.78, 0, cos(rad(i * 45)) * 1.86, sin(rad(i * 45)) * 1.86, "frame", { rx = i * 45, name = "Wheel" })
			end
			for i = 0, 1 do
				w:bar(0.3 + i * 0.02, 3.6, 0.32, 0, 0, 0, "wood", { rx = i * 90 + 20, name = "Wheel" })
			end
			w:roll(0.8, 0.95, 0, 0, 0, "dark+")
		end
		pen:roll(6.4, 0.4, 0, 2.1, -0.4, "dark+")
		pen:beam({ 0, 2.5, 3.4 }, { 0, 0, 4.2 }, 0.4, 0.4, "frame-")
		if o.load ~= "none" then
			for i, q in { { -1.2, 2.7, -2, 1.1 }, { 0.9, 2.7, -2.1, 1 }, { -0.9, 2.7, 0.2, 1.2 }, { 1.2, 2.7, 0.3, 0.95 }, { -1.1, 2.7, 2.2, 0.9 }, { 0.8, 2.7, 2.2, 1.15 }, { 0, 3.9, -0.9, 0.95 }, { 0.2, 4, 1.2, 0.8 } } do
				pumpkin(p:at(q[1], q[2], q[3], i * 70, random:number(-8, 8)), q[4], i <= 4 and i ~= 2)
			end
		end
	end,
}

local function mug(pen: any)
	pen:pole(0.75, 0.62, 0, 0, 0, "wood+", PASS)
	pen:pole(0.12, 0.66, 0, 0.12, 0, "dark+", PASS)
	pen:pole(0.14, 0.56, 0, 0.72, 0, "white", PASS)
	pen:bar(0.12, 0.42, 0.16, 0.46, 0.4, 0, "wood", PASS)
end

Market["inn-table"] = {
	say = "A round table with stools, two mugs and a candle.", size = { 10, 4.4, 10 }, folder = "Props", flat = 4, free = true, options = { stools = "turns of the stools { 20, 150, 265 }" },
	make = function(pen: any, o: any)
		pen:form("round-table", 4.83, 3.24, 4.81, 0, 1.62, 0, "wood")
		for _, a in o.stools or { 20, 150, 265 } do
			pen:at(0, 0, 0, a):form("stool", 1.55, 1.78, 1.55, 0, 0.89, 3.7, "wood~", { ry = a * 3 })
		end
		mug(pen:at(0.8, 3.22, 0.9, 30))
		mug(pen:at(-1.1, 3.22, -0.2, 200))
		for i, c in { { 0.1, -0.9, 0.7 }, { 0.42, -0.72, 0.45 } } do
			pen:pole(c[3], 0.3, c[1], 3.2, c[2], "white", PASS)
			pen:egg(0.16, 0.34, 0.16, c[1], 3.36 + c[3], c[2], "glow", { pass = true, name = if i == 1 then "Flame" else nil })
		end
	end,
}

Market["garden-beds"] = {
	say = "Two raised beds with cabbages, and beans that climb on canes.", size = { 18.6, 7, 15 }, folder = "Props", flat = 6, options = {},
	make = function(pen: any)
		local random = pen.random
		for b = 0, 1 do
			local q = pen:at(0, 0, b * 6.4)
			q:box(17.4, 0.9, 3.5, 0, -0.35, 0, "soil")
			for _, s in { -1, 1 } do
				q:box(18, 1.2 + s * 0.04, 0.5, 0, -0.4, s * 1.9, "wood")
				q:box(0.5, 1.25, 4.1, s * 8.8, -0.42, 0, "wood")
			end
			for i = 0, 6 do
				local k = random:number(0.82, 1.15)
				local c = q:at(-7.2 + i * 2.4 + random:number(-0.2, 0.2), 0.5, random:number(-0.25, 0.25), random:number(0, 360))
				if i == 4 and b == 0 then -- one was pulled out, the hole is still there
					continue
				end
				for l = 0, 2 do
					c:at(0, 0, 0, l * 120 + i * 20):pole(0.1, 1.35 * k, 0, 0.36 * k, 0.6 * k, if b == 0 then "leaf~" else "leaf2~", { rx = -40, pass = true, name = "Cabbage" })
				end
				c:egg(1.05 * k, 0.95 * k, 1.05 * k, 0, 0.42 * k, 0, if b == 0 then "leaf+" else "#8574A3", { pass = true, name = "Cabbage" })
			end
		end
		for i = 0, 2 do -- three tents of canes with leaves that climb
			local t = pen:at(-6 + i * 6, 0, -5)
			for k = 0, 2 do
				t:at(0, 0, 0, k * 120 + 20):beam({ 0, -0.3, 1.5 }, { 0, 6.8, -0.2 }, 0.26, 0.26, "plank", PASS)
			end
			t:form("clump", 3, 5.2 - i % 2, 2.8, 0, 2.6, 0, "leaf~", { ry = i * 80, pass = true, name = "Beans" })
			for k = 0, 3 do
				t:bar(0.3, 0.3, 0.3, sin(k * 1.9) * 1.1, 1.6 + k * 0.9, cos(k * 1.9) * 1.1, "flower~", { rx = 45, ry = k * 30, pass = true })
			end
		end
	end,
}

Market.pennants = {
	say = "Pointed flags in three colours on a rope between two places.", size = { 21, 5.4, 2 }, folder = "Props", line = true, air = true, pass = true,
	options = { from = "{ x, y, z }", to = "{ x, y, z }", sag = "how deep it hangs (3)", colours = "looks { \"cloth\", \"cloth2\", \"accent2\" }", n = "how many flags (one for 2.7 studs)" },
	make = function(pen: any, o: any)
		local a, b = o.from or { -10, 12, 0 }, o.to or { 10, 12, 0 }
		local looks = o.colours or { "cloth", "cloth2", "accent2" }
		for _, e in { a, b } do
			pen:dot(0.5, e[1], e[2], e[3], "dark+", PASS)
		end
		local n = o.n or math.max(4, floor(sqrt((b[1] - a[1]) ^ 2 + (b[3] - a[3]) ^ 2) / 2.7))
		local points = pen:rope(a, b, o.sag or 3, n, 0.14, "rope")
		for i = 1, n do
			local p, q = points[i], points[i + 1]
			local c = pen:at((p[1] + q[1]) / 2, (p[2] + q[2]) / 2, (p[3] + q[3]) / 2, math.deg(math.atan2(-(q[3] - p[3]), q[1] - p[1])), (i % 3 - 1) * 5)
			Solid.tri(c, { -0.95, -0.04, 0 }, { 0.95, -0.04, 0 }, { 0, -2.3, 0 }, looks[(i - 1) % #looks + 1], 0.12, { pass = true, name = "Flag" })
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- those who carry and are carried

Market["pack-tower"] = {
	say = "A slim timber tower as high as a door, with four slits, bent nails all over and two red straps to carry it on the back.", size = { 7, 11, 7 }, folder = "Props", flat = 3, options = {},
	make = function(pen: any)
		Solid.drum(pen, 2.35, 0.7, 0, 0, 0, "base", 8)
		Solid.drum(pen, 2.05, 0.5, 0, 0.7, 0, "stone", 8)
		for f = 0, 3 do -- four sides of planks that lean in a little
			local s = pen:at(0, 1.2, 0, f * 90)
			for i = 0, 2 do
				s:box(0.98, 4.5, 0.4, -0.99 + i * 0.99, 0, 1.32, "wood~", { rx = -3 })
			end
			s:box(3.2, 0.5, 0.36, 0, 0.35, 1.52, "dark+")
			s:box(3, 0.5, 0.36, 0, 3.2, 1.4, "dark+")
		end
		pen:box(2.5, 4.4, 2.5, 0, 1.2, 0, "wood-")
		for _, x in { -1, 1 } do
			for _, z in { -1, 1 } do
				pen:beam({ x * 1.56, 1, z * 1.56 }, { x * 1.32, 5.8, z * 1.32 }, 0.55, 0.55, "frame")
			end
		end
		-- the head juts out, one slit to each side
		pen:box(4, 0.5, 4, 0, 5.6, 0, "frame")
		pen:box(3.5, 1.9, 3.5, 0, 6.1, 0, "plank")
		pen:box(4, 0.45, 4, 0, 7.9, 0, "frame")
		for f = 0, 3 do
			local s = pen:at(0, 6.1, 0, f * 90)
			s:box(1.5, 0.55, 0.3, 0, 0.72, 1.68, "dark-")
			s:bar(1.9, 0.26, 0.4, 0, 1.4, 1.78, "frame", { rz = if f % 2 == 0 then 5 else -4 })
			s:box(0.5, 1.9, 0.5, 1.75, 0, 1.75, "frame")
		end
		Solid.lathe(pen:at(0, 8.3, 0, 45), { { 3.7, -0.35 }, { 2.1, 0.9 }, { 0, 3 } }, 4, { "roof-", "roof" }, 0.4)
		for i, n in { { 34, 2.6 }, { 78, 4.4 }, { 128, 3 }, { 200, 2.2 }, { 236, 4.6 }, { 322, 3.4 }, { 292, 2 } } do -- bent nails
			local s, up = pen:at(0, n[2], 0, n[1]), if i % 2 == 0 then 1 else -0.8
			s:beam({ 0, 0, 1.3 }, { 0, 0.05, 2.25 }, 0.2, 0.2, "metal", PASS)
			s:beam({ 0, 0.05, 2.25 }, { 0.12, 0.5 * up, 2.7 }, 0.2, 0.2, "metal", { more = 0.1, pass = true })
			s:bar(0.52, 0.16, 0.52, 0.14, 0.6 * up, 2.74, "metal-", { rx = 50, pass = true })
		end
		for _, x in { -1.05, 1.05 } do -- red straps with buckles that are far too large: whoever sees them knows that this can be lifted
			local points = { { x, 5.4, 1.5 }, { x * 1.12, 5.3, 2.5 }, { x * 1.2, 4.2, 3.05 }, { x * 1.16, 2.7, 2.9 }, { x, 1.7, 1.6 } }
			for i = 1, 4 do
				pen:beam(points[i], points[i + 1], 0.24, 0.72 - i * 0.01, "accent", { more = 0.2, pass = true, name = "Strap" })
			end
			pen:bar(1.1, 0.95, 0.3, x * 1.19, 3.55, 3.06, "gold", { rx = -4, pass = true, name = "Buckle" })
			pen:bar(0.62, 0.45, 0.38, x * 1.19, 3.55, 3.08, "accent-", { rx = -4, pass = true })
		end
	end,
}

Market.potling = {
	raised = function(o: any): number
		return if o.pose == "run" then 0.6 else 0
	end,
	say = "A small round guest with a pot over the brow, a napkin and a wooden spoon.", size = { 3, 4.8, 2.4 }, folder = "Props", stem = 1.2, lazy = 10, options = { pose = "stand or run", loaf = "true: carries a loaf", look = "turn of the head" },
	make = function(pen: any, o: any)
		local run = o.pose == "run"
		local skin, sack = "#BDB586", "rope"
		local base = pen:at(0, if run then 0.32 else 0, 0, 0, if run then 12 else 0)
		for _, s in { -1, 1 } do -- legs in short trousers
			local hip = base:at(s * 0.36, 0.95, 0, 0, if run then s * 52 else 0)
			hip:tube({ 0, 0.1, 0 }, { 0, -0.42, 0 }, 0.52, sack .. "-", PASS)
			hip:tube({ 0, -0.36, 0 }, { 0, -0.72, if run then -0.2 * s - 0.1 else 0 }, 0.34, skin, PASS)
			hip:egg(0.52, 0.34, 0.8, 0, -0.8, if run then 0.05 - 0.2 * s else 0.14, "door-", { rx = if run then -s * 14 else 0, pass = true })
		end
		-- the body in a flour sack, the napkin over it
		base:egg(1.56, 1.55, 1.36, 0, 1.32, 0, sack, PASS)
		base:egg(1.5, 0.5, 1.32, 0, 1, 0, sack .. "-", PASS)
		base:bar(0.42, 0.42, 0.1, 0.34, 1.1, 0.66, "accent2", { rx = 8, rz = 8, pass = true }) -- a patch
		base:egg(1.34, 0.42, 1.24, 0, 1.92, 0.02, "white", PASS)
		base:bar(0.96, 0.96, 0.12, 0, 1.74, 0.69, "white", { rx = 14, rz = 45, pass = true })
		for _, s in { -1, 1 } do
			base:egg(0.7, 0.34, 0.16, s * 0.3, 1.98, -0.68, "white-", { rz = s * 32, pass = true })
		end
		local h = base:at(0, 2.62, 0.04, o.look or 0, if run then -8 else 0, if run then -4 else 0)
		h:egg(2, 1.52, 1.72, 0, 0, 0, skin, { name = "Head", pass = true })
		h:egg(1.5, 0.8, 1.4, 0, -0.34, 0.14, skin, PASS)
		for _, s in { -1, 1 } do
			h:egg(0.56, 0.64, 0.24, s * 0.4, 0.1, 0.76, "white", { ry = s * 18, pass = true })
			h:egg(0.3, 0.4, 0.14, s * 0.36, 0.08, 0.885, "#2C2A2E", { ry = s * 14, pass = true })
			h:dot(0.13, s * 0.36 + 0.06, 0.18, 0.95, "white", PASS)
			h:egg(0.36, 0.22, 0.16, s * 0.7, -0.26, 0.62, "#D79A84", { ry = s * 40, pass = true })
			h:bar(0.5, 0.11, 0.14, s * 0.42, 0.52, 0.8, "door-", { rz = s * (if run then -14 else 8), ry = s * 18, pass = true })
		end
		h:egg(0.27, 0.27, 0.27, 0, -0.08, 0.92, skin .. "-", PASS)
		h:egg(0.62, 0.42, 0.2, 0, -0.44, 0.75, "#2C2A2E", PASS) -- an open mouth that laughs
		h:egg(0.42, 0.2, 0.16, 0, -0.55, 0.79, "#D08C7C", PASS)
		h:egg(0.78, 0.26, 0.24, 0, -0.29, 0.76, skin, PASS)
		-- the pot: rim, belly, bottom, two handles, one dent
		local p = h:at(0, 0.5, -0.06, 0, -7, 5)
		p:pole(0.2, 2.24, 0, 0, 0, COPPER .. "-", PASS)
		p:pole(1.02, 2.06, 0, 0.12, 0, COPPER, { name = "Pot", pass = true })
		p:pole(0.16, 1.86, 0, 1.12, 0, COPPER, PASS)
		p:pole(0.1, 2.09, 0, 0.78, 0, COPPER .. "-", PASS)
		for _, s in { -1, 1 } do
			for _, z in { -0.24, 0.24 } do
				p:tube({ s * 0.98, 0.64, z }, { s * 1.34, 0.7, z }, 0.16, COPPER .. "-", PASS)
			end
			p:tube({ s * 1.34, 0.7, -0.27 }, { s * 1.34, 0.7, 0.27 }, 0.17, COPPER .. "-", PASS)
		end
		p:egg(0.5, 0.36, 0.12, 0.42, 0.44, 0.93, COPPER .. "-", { ry = 24, pass = true })
		-- one hand holds the spoon by its handle, bowl up; the other hugs the loaf
		local a = if run then base:at(-0.72, 1.76, 0, 0, -14, -108) else base:at(-0.72, 1.76, 0, 0, -70)
		a:tube({ 0, 0, 0 }, { -0.12, -0.72, 0 }, 0.32, skin, PASS)
		a:egg(0.42, 0.42, 0.42, -0.14, -0.86, 0, skin, PASS)
		local s = if run then a:at(-0.14, -0.86, 0, 0, 0, 128) else a:at(-0.14, -0.86, 0, 0, 80)
		s:tube({ 0, -0.45, 0 }, { 0, 1.1, 0 }, 0.17, "plank", PASS)
		s:egg(0.56, 0.8, 0.24, 0, 1.4, 0, "plank", { name = "Spoon", pass = true })
		s:egg(0.38, 0.56, 0.12, 0, 1.42, 0.09, "wood-", PASS)
		if o.loaf then
			base:tube({ 0.7, 1.72, 0.1 }, { 1.02, 1.3, 0.55 }, 0.32, skin, PASS)
			base:tube({ 1.02, 1.3, 0.55 }, { 0.62, 1.22, 1.1 }, 0.3, skin, PASS)
			base:egg(0.4, 0.4, 0.4, 0.55, 1.22, 1.14, skin, PASS)
			loaf(base:at(0.62, 1.12, 0.86, 62, 0, 16), "long", 0.92)
		else
			base:tube({ 0.7, 1.76, 0 }, { 0.98, 1.1, 0.12 }, 0.32, skin, PASS)
			base:egg(0.42, 0.42, 0.42, 1, 0.98, 0.14, skin, PASS)
		end
	end,
}

return Market

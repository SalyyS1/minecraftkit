--!strict
-- @part world/pieces/plants | trees, bushes, rocks, flowers, grass, crops, mushrooms for six styles | needs world/pen
--
-- No ball on a stick: a trunk of 3 studs or more with a foot of roots, branches, and a crown wider than high of eight or nine soft
-- clumps, dark below and light on top. All of it in plain colour (pen:form), never a photo of grass wrapped around a shape.
-- `stem` is the radius a player walks into; crowns can be walked under and never collide.
-- vary = how much copies differ in size, free = every copy has its own turn.

local Lamps = require("./lamps")

local Plants: { [string]: any } = {}

local LEAF = { pass = true, name = "Leaves" }
local function leaves(extra: any): any
	local all = table.clone(LEAF)
	for key, value in extra do
		all[key] = value
	end
	return all
end

-- One clump of leaves with its own turn. x, y, z is its middle.
local function clump(pen: any, w: number, h: number, x: number, y: number, z: number, look: string)
	local random = pen.random
	pen:form("clump", w, h, w * random:number(0.88, 1.04), x, y, z, look, leaves({ ry = random:number(0, 360), rx = random:number(-6, 6), rz = random:number(-6, 6) }))
end

-- A trunk of `n` pieces that leans a little more with each; gives a pen at its upper end. For thin trees and dead ones.
local function trunk(pen: any, high: number, thick: number, n: number, lean: number, round: boolean?): any
	local random = pen.random
	local at = pen:at(0, 0, 0, random:number(0, 360))
	for i = 1, n do
		at = at:at(0, 0, 0, random:number(-30, 30), 0, random:number(lean * 0.5, lean))
		local d = thick * (1 - 0.42 * (i - 1) / n)
		local h = high / n
		if round then
			at:pole(h + 0.25, d, 0, -0.1, 0, "trunk", { name = "Trunk" })
		else
			at:box(d, h + 0.3, d, 0, -0.1, 0, "trunk", { name = "Trunk", ry = i * 22 })
		end
		at = at:at(0, h, 0)
	end
	return at
end

-- Where the clumps of a crown sit: x, y, z and width as shares of the tree, and the tone: 1 dark below, 2 middle, 3 light on top.
local CROWN = {
	{ 0, 0.82, 0, 0.6, 3 }, { 0.3, 0.68, 0.06, 0.5, 2 }, { -0.28, 0.7, 0.12, 0.5, 2 }, { 0.04, 0.66, 0.3, 0.5, 2 }, { -0.06, 0.68, -0.3, 0.52, 2 },
	{ 0.24, 0.55, 0.26, 0.42, 1 }, { -0.3, 0.56, -0.18, 0.42, 1 }, { 0.22, 0.56, -0.26, 0.42, 1 }, { -0.2, 0.54, 0.28, 0.38, 1 },
}
-- A broad leaf tree. o: h height, w width of the crown, leaf look, thick trunk
local function broad(pen: any, o: any)
	local random = pen.random
	local h, w, leaf = o.h, o.w, o.leaf
	local thick = o.thick or math.max(3, w * 0.16)
	local body = pen:at(0, 0, 0, 0, random:number(-2.5, 2.5), random:number(-2.5, 2.5))
	body:form("root", thick * 2, thick, thick * 1.95, 0, thick * 0.36, 0, "trunk", { name = "Trunk", ry = random:number(0, 360), pass = true })
	body:form("trunk", thick, h * 0.6, thick, 0, h * 0.29, 0, "trunk", { name = "Trunk", ry = random:number(0, 360) })
	for i = 1, 3 do
		local arm = body:at(0, 0, 0, i * 120 + random:number(-20, 20))
		arm:tube({ 0, h * 0.34, 0 }, { 0, h * 0.58, w * 0.27 }, thick * 0.38, "trunk", { pass = true, name = "Branch" })
	end
	local shown = pen:look(leaf .. "~")
	local tones = { pen.shade(shown.Color, 0.84), shown.Color, pen.shade(shown.Color, 1.1) }
	for _, c in CROWN do
		local s = c[4] * w * random:number(0.94, 1.08)
		local look = table.clone(shown)
		look.Color = tones[c[5]]
		clump(body, s, s * (if c[5] == 3 then 0.6 else 0.66), c[1] * w * 0.98, c[2] * h, c[3] * w * 0.98, look :: any)
	end
end

-- A fir: folded skirts over each other on a trunk, dark below, a little lighter to the top. o: high, wide, tiers, bare (share of the trunk without skirts), leaf, thick
local function fir(pen: any, o: any)
	local random = pen.random
	local high, n, bare = o.high, o.tiers or 4, o.bare or 0.14
	local wide, thick = o.wide or high * 0.5, o.thick or math.max(2.4, high * 0.09)
	local lean = pen:at(0, 0, 0, 0, random:number(-1.8, 1.8), random:number(-1.8, 1.8))
	lean:form("trunk", thick, high * (bare + 0.34), thick, 0, high * (bare + 0.34) / 2 - 0.4, 0, "trunk", { name = "Trunk", ry = random:number(0, 360) })
	local shown = pen:look(o.leaf .. "~")
	local from = high * bare
	local step = (high - from) / (n + 0.75)
	for i = 1, n do
		local s = wide * (1.02 - 0.72 * (i - 1) / n) * random:number(0.95, 1.05)
		local h = step * 1.75
		local look = table.clone(shown)
		look.Color = pen.shade(shown.Color, 0.82 + 0.3 * (i - 1) / n)
		lean:form("skirt", s, h, s, random:number(-0.3, 0.3), from + (i - 1) * step + h / 2, random:number(-0.3, 0.3), look, leaves({ ry = i * 67 + random:number(-20, 20), rx = random:number(-3, 3), rz = random:number(-3, 3) }))
	end
end
Plants.broad = { hidden = true, make = broad }
Plants.fir = { hidden = true, make = fir }

Plants["round-tree"] = {
	say = "A leaf tree with a broad crown of soft clumps on a thick trunk.", size = { 21, 24, 21 }, stem = 1.8, vary = 0.14, free = true, sink = 0.6, folder = "Plants",
	options = { high = "whole height (24)", leaf = "look of the leaves (leaf)" },
	make = function(pen: any, o: any)
		local h = o.high or pen.random:number(22, 26)
		broad(pen, { h = h, w = h * pen.random:number(0.8, 0.92), leaf = o.leaf or "leaf" })
	end,
}

Plants["low-tree"] = {
	say = "The leaf tree of a village, now and then in another tone.", size = { 18, 21, 18 }, stem = 1.7, vary = 0.18, free = true, sink = 0.6, folder = "Plants",
	options = { leaf = "leaf, leaf2 or leaf3 (leaf)", high = "whole height (21)" },
	make = function(pen: any, o: any)
		local random = pen.random
		local h = o.high or random:number(18.5, 23)
		broad(pen, { h = h, w = h * random:number(0.8, 0.94), leaf = o.leaf or (if random:chance(0.25) then "leaf2" else "leaf") })
	end,
}

-- A fir of skirts: four sided roofs over each other, each turned a little.
Plants.pine = {
	say = "A fir with four or five skirts.", size = { 13, 27, 13 }, stem = 1.4, vary = 0.22, free = true, sink = 0.5, folder = "Plants",
	options = { high = "whole height (27)", leaf = "look (leaf-)", tiers = "how many skirts (4)" },
	make = function(pen: any, o: any)
		fir(pen, { high = o.high or 27, tiers = o.tiers or 4, leaf = o.leaf or "leaf-" })
	end,
}

-- Very tall, bare below: a wood of these is dark above and open at eye height. The trunk is wider than a body.
Plants["tall-pine"] = {
	say = "A tall dark fir with a trunk wider than a body, bare below, for deep woods.", size = { 21, 66, 21 }, stem = 2.8, vary = 0.16, free = true, sink = 0.8, folder = "Plants",
	options = { high = "whole height (62)", simple = "true: fewer parts, for the far rows" },
	make = function(pen: any, o: any)
		local random = pen.random
		local high = o.high or random:number(56, 72)
		if not o.simple then
			pen:form("root", 10, 5, 10, 0, 1.6, 0, "trunk", { name = "Trunk", pass = true, ry = random:number(0, 360) })
			for _ = 1, 2 do -- dead stubs under the crown
				local y = high * random:number(0.16, 0.3)
				pen:at(0, 0, 0, random:number(0, 360)):tube({ 0, y, 1.5 }, { 0, y + random:number(0.4, 1.6), random:number(4, 6) }, 0.8, "trunk", { pass = true, name = "Branch" })
			end
		end
		fir(pen, { high = high, bare = 0.34, tiers = if o.simple then 3 else 4, wide = high * 0.33, thick = 5, leaf = "leaf" })
	end,
}

-- The old tree that everybody in the wood knows: hollow, with a door, warm windows, and lanterns in its branches.
Plants["lantern-tree"] = {
	say = "A giant hollow tree with a door, lit windows and lanterns in its branches. The landmark of a dark wood.", size = { 58, 92, 58 }, stem = 10, folder = "Buildings", flat = 12, sink = 0.6,
	options = { high = "height of the trunk (46)", lanterns = "how many (15)", door = "false: no door", leaf = "look of the leaves (leaf)" },
	make = function(pen: any, o: any)
		local random, leaf = pen.random, o.leaf or "leaf"
		local high = o.high or 46
		-- the trunk: turned blocks that get thinner and lean a little, each with ribs of bark
		local at: any, wide, n = pen:at(0, 0, 0), 15, 5
		local levels: { any } = {}
		for i = 1, n do
			local h = high / n
			for k = 0, 1 do
				at:box(wide * (1 - k * 0.06), h + 1.4 + k * 0.3, wide * (0.72 + k * 0.2), 0, -0.6 - k * 0.15, 0, if k == 0 then "trunk" else "trunk-", { ry = 45 * k + i * 11, name = "Trunk" })
			end
			for k = 0, 4 do
				at:at(0, 0, 0, k * 72 + i * 31):bar(1.5, h * 1.15, 1.7, 0, h * 0.5, wide * 0.46, "trunk~", { rx = random:number(-4, 1), rz = random:number(-7, 7), name = "Bark" })
			end
			levels[i] = at
			at = at:at(0, h, 0, 0, random:number(-3, 3), random:number(-3.4, 3.4))
			wide *= 0.86
		end
		-- roots that hold the ground
		for i = 0, 7 do
			local a = i * 45 + random:number(-12, 12)
			local p = pen:at(0, 0, 0, a)
			if o.door == false or math.abs((a + 180) % 360 - 180) > 30 then -- the way to the door stays free
				local far = random:number(14, 21)
				p:beam({ 0, 7.5, 5 }, { random:number(-2, 2), 2, far * 0.62 }, 3.6, 3, "trunk", { more = 1.6, name = "Root" })
				p:beam({ 0, 2.2, far * 0.58 }, { random:number(-4, 4), -0.9, far }, 2.4, 2.1, "trunk~", { more = 1.2, name = "Root" })
			end
		end
		-- the door in the hollow foot, with a round light over it and steps
		if o.door ~= false then
			local d = pen:at(0, 0.6, 7)
			d:box(7.4, 10.6, 2.4, 0, 0, 0, "trunk-")
			d:pyramid(9, 3, 3.4, 0, 10.2, 0.2, "trunk")
			local leafDoor = d:group("Door", -2.4, 0, 1.4, 0)
			leafDoor:box(4.8, 8.6, 0.5, 2.4, 0.1, 0, "door", { name = "Leaf" })
			for _, y in { 1.6, 6.4 } do
				leafDoor:box(4.6, 0.6, 0.7, 2.4, y, 0, "dark", { pass = true, name = "Hinge" })
			end
			leafDoor:box(1.5, 1.7, 0.6, 2.4, 5.1, 0, "window", { pass = true, name = "Pane" })
			leafDoor:tag(leafDoor.model, "Door", { Open = false })
			d:box(8, 0.8, 3, 0, -0.8, 2.4, "stone", { name = "Step" })
			d:box(9.4, 0.8, 4.4, 0, -1.5, 3.4, "stone-", { name = "Step" })
			Lamps["wall-lantern"].make(d:at(3.2, 7.4, 1.2), { light = 2.2, range = 26 })
		end
		for i, one in { { 2, 70, 3 }, { 2, -58, 6 }, { 3, 12, 4 }, { 4, -100, 2 }, { 4, 118, 5 } } do -- windows in the bark
			local p = levels[one[1]]:at(0, one[3], 0, one[2])
			local far = 15 * 0.86 ^ (one[1] - 1) * 0.5
			p:box(3, 4, 1.2, 0, 0, far, "trunk-", { rz = (i % 3 - 1) * 5 })
			p:box(1.9, 2.8, 1.4, 0, 0.6, far, "window", { name = "Pane", pass = true, rz = (i % 3 - 1) * 5 })
		end
		-- branches: thick at the trunk, bent upwards, a crown of large turned blocks at each end
		local ends: { any } = {}
		for i = 0, 6 do
			local p = at:at(0, -random:number(1, 13), 0, i * 51.4 + random:number(-10, 10))
			local far, up = random:number(12, 20), random:number(5, 13)
			p:beam({ 0, -2, 0 }, { 0, up * 0.35, far * 0.55 }, 3.2, 3, "trunk", { more = 1.4, pass = true, name = "Branch" })
			p:beam({ 0, up * 0.32, far * 0.5 }, { random:number(-3, 3), up, far }, 2.2, 2, "trunk~", { more = 1, pass = true, name = "Branch" })
			local c = p:at(0, up + 2, far)
			local s = random:number(14, 19)
			clump(c, s * 1.25, s * 0.7, 0, 1, 0, leaf .. "~-")
			clump(c, s * 0.95, s * 0.6, random:number(-3, 3), 7, random:number(-3, 3), leaf .. "~")
			table.insert(ends, { p, far, up })
		end
		clump(at, 33, 18, 0, 9, 0, leaf .. "~")
		clump(at, 25, 15, 2, 19, -1, leaf .. "~+")
		clump(at, 16, 11, -2, 27, 1, leaf .. "~++")
		-- lanterns at ropes of different length; every second one gives light
		for i = 1, o.lanterns or 15 do
			local one = ends[(i - 1) % #ends + 1]
			local p, far, up = one[1], one[2], one[3]
			local z = far * random:number(0.45, 1.15)
			local long = random:number(5, 19)
			local x = random:number(-5, 5)
			local top = up * 0.5
			p:box(0.14, long, 0.14, x, top - long, z, "dark", { pass = true, name = "Rope" })
			local lamp = p:at(x, top - long - 1.6, z, random:number(0, 90)):sized(random:number(1.3, 2))
			local glass = Lamps.lantern.make(lamp, 1)
			if i % 2 == 1 then
				lamp:light(glass, "Point", { brightness = 1.8, range = 18 })
			end
		end
		pen.model:AddTag("Lamp")
	end,
}

Plants["dead-tree"] = {
	say = "A bare, crooked tree.", size = { 12, 20, 12 }, stem = 0.9, vary = 0.2, free = true, sink = 0.5, folder = "Plants", options = { simple = "it is simple already" },
	make = function(pen: any)
		local random = pen.random
		local top = trunk(pen, 11, 1.8, 3, 9)
		for i = 1, 4 do
			local p = top:at(0, -random:number(0, 5), 0, i * 90 + random:number(-25, 25))
			local a, b = { 0, 0, 0 }, { 0, random:number(2.5, 4.5), random:number(2.6, 4) }
			local c = { random:number(-1.5, 1.5), b[2] + random:number(1.5, 3.4), b[3] + random:number(0.6, 2.2) }
			p:beam(a, b, 0.65, 0.65, "trunk", { pass = true, more = 0.3, name = "Branch" })
			p:beam(b, c, 0.4, 0.4, "trunk", { pass = true, more = 0.2, name = "Branch" })
			p:beam(b, { -c[1], b[2] + 0.6, c[3] + 0.6 }, 0.3, 0.3, "trunk", { pass = true, name = "Branch" })
		end
	end,
}

Plants.palm = {
	say = "A palm that leans over the beach.", size = { 16, 19, 16 }, stem = 0.8, vary = 0.14, free = true, sink = 0.7, folder = "Plants",
	options = { high = "length of the trunk (15)", lean = "degrees at the top (28)" },
	make = function(pen: any, o: any)
		local random = pen.random
		local high, lean = o.high or random:number(12, 17), o.lean or random:number(16, 34)
		local n = 6
		local at = pen
		pen:pole(1, 2.2, 0, -0.3, 0, "trunk", { name = "Root" })
		for i = 1, n do
			at = at:at(0, 0, 0, 0, 0, -lean / n)
			at:pole(high / n + 0.3, 1.45 - i * 0.1, 0, 0, 0, if i % 2 == 0 then "trunk" else "trunk+", { name = "Trunk" })
			at = at:at(0, high / n, 0)
		end
		local crown = at:at(0, 0, 0, 0, 0, lean * 0.7)
		for i = 1, 8 do
			local p = crown:at(0, 0, 0, i * 45 + random:number(-10, 10))
			local tilt = random:number(-24, -8)
			local look = if i % 3 == 0 then "leaf2~" else "leaf~"
			local a = p:at(0, 0, 0, 0, tilt)
			a:bar(1.7, 0.2, 4.4, 0, 0, 2.1, look, LEAF)
			local b = a:at(0, 0, 4.1, 0, 36)
			b:bar(1.8, 0.18, 3.6, 0, 0, 1.6, look, LEAF)
			local c = b:at(0, 0, 3.1, 0, 32)
			c:wedge(1.6, 0.16, 2.8, 0, -0.08, 1.2, look, leaves({ ry = 180 }))
		end
		for i = 1, 3 do
			crown:at(0, 0, 0, i * 120):ball(1.15, 0, -0.55, 0.85, "wood-", { pass = true, name = "Coconut" })
		end
	end,
}

Plants["toy-tree"] = {
	say = "A toy tree: a fat trunk and a crown like a cloud.", size = { 19, 22, 19 }, stem = 1.8, vary = 0.16, free = true, folder = "Plants",
	options = { leaf = "leaf, leaf2 or leaf3" },
	make = function(pen: any, o: any)
		local random = pen.random
		local h = random:number(20, 24)
		broad(pen, { h = h, w = h * 0.92, leaf = o.leaf or (if random:chance(0.3) then "leaf2" else "leaf"), thick = 3.8 })
	end,
}

Plants["toy-tree-tall"] = {
	say = "A toy fir of four bent skirts.", size = { 15, 27, 15 }, stem = 1.5, vary = 0.18, free = true, folder = "Plants",
	options = { leaf = "leaf or leaf2" },
	make = function(pen: any, o: any)
		fir(pen, { high = 27, tiers = 4, wide = 15, thick = 3, leaf = o.leaf or "leaf-" })
	end,
}

Plants["street-tree"] = {
	say = "A small tree in an iron grate, lit from below.", size = { 13, 17, 13 }, stem = 1, vary = 0.1, free = true, folder = "Plants",
	options = { leaf = "look (leaf3)", light = "false: no light" },
	make = function(pen: any, o: any)
		pen:box(6.4, 0.22, 6.4, 0, 0, 0, "dark", { name = "Grate" })
		pen:box(5.2, 0.28, 5.2, 0, 0, 0, "soil")
		for i = -1, 1 do
			pen:box(5.8, 0.34, 0.3, 0, 0, i * 1.6, "metal-", { pass = true })
		end
		broad(pen, { h = 16.5, w = 13, leaf = o.leaf or "leaf3", thick = 1.9 })
		if o.light ~= false then
			local lamp = pen:box(0.7, 0.35, 0.7, 2.2, 0.2, 2.2, "glow", { pass = true, name = "Lamp" })
			pen:light(lamp, "Spot", { brightness = 1.6, range = 18, angle = 80, face = "Top" })
		end
	end,
}

Plants["glass-tree"] = {
	say = "A small tree under a glass tube with a ring of light, for places without sun.", size = { 8, 13, 8 }, stem = 3.4, folder = "Plants",
	options = { light = "false: no light" },
	make = function(pen: any, o: any)
		local random = pen.random
		pen:pole(1.5, 7.6, 0, 0, 0, "wall")
		pen:pole(0.3, 8, 0, 1.3, 0, "accent")
		pen:pole(0.3, 6.6, 0, 1.5, 0, "soil")
		pen:pole(9.4, 6.8, 0, 1.6, 0, "glass", { name = "Tube", CanCollide = true })
		pen:pole(1.2, 7.6, 0, 11, 0, "wall")
		local ring = pen:pole(0.2, 6, 0, 10.8, 0, "glow", { name = "Lamp", pass = true })
		local top = trunk(pen:at(0, 1.6, 0), 3.6, 0.7, 2, 7, true)
		for i = 1, 5 do
			local a = math.rad(i * 72)
			clump(top, random:number(2.4, 3.2), random:number(1.8, 2.3), math.cos(a) * 1.1, random:number(0.2, 1.4), math.sin(a) * 1.1, "leaf~")
		end
		clump(top, 3, 2.2, 0, 2.2, 0, "leaf2~")
		if o.light ~= false then
			pen:light(ring, "Spot", { brightness = 2.4, range = 14, angle = 110, face = "Bottom" })
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- bushes and small green

-- Three clumps against each other: large, middle, small.
local function bushy(pen: any, s: number, leaf: string)
	local random = pen.random
	clump(pen, s, s * 0.66, 0, s * 0.27, 0, leaf .. "~")
	local a = pen:at(0, 0, 0, random:number(0, 360))
	clump(a, s * 0.7, s * 0.46, s * 0.55, s * 0.18, s * 0.1, leaf .. "~-")
	clump(a, s * 0.5, s * 0.36, -s * 0.42, s * 0.14, s * 0.34, leaf .. "~+")
end

local function dotted(pen: any, s: number, look: any, n: number)
	local random = pen.random
	for i = 1, n do
		pen:at(0, 0, 0, i * 360 / n + random:number(-20, 20)):form("clump", 0.7, 0.6, 0.7, 0, s * random:number(0.34, 0.52), s * random:number(0.22, 0.42), look, { pass = true, name = "Flower" })
	end
end

Plants.bush = {
	say = "A bush of soft clumps, sometimes with flowers.", size = { 7, 4, 7 }, vary = 0.25, free = true, sink = 0.3, pass = true, folder = "Plants", options = { flowers = "true or false" },
	make = function(pen: any, o: any)
		bushy(pen, 5.4, "leaf")
		if o.flowers or (o.flowers == nil and pen.random:chance(0.3)) then
			dotted(pen, 5.4, pen:look("flower~"), 5)
		end
	end,
}

Plants["low-bush"] = {
	say = "A low bush of three clumps.", size = { 6, 4, 6 }, vary = 0.25, free = true, sink = 0.35, pass = true, folder = "Plants", options = { leaf = "look (leaf)" },
	make = function(pen: any, o: any)
		bushy(pen, 5, o.leaf or "leaf")
	end,
}

Plants["toy-bush"] = {
	say = "A toy bush: a round clump with a small one beside it and big flowers.", size = { 7, 4, 7 }, vary = 0.2, free = true, folder = "Plants", options = {},
	make = function(pen: any)
		bushy(pen, 5.6, "leaf")
		dotted(pen, 5.6, pen:look("flower~"), 4)
	end,
}

Plants.hedge = {
	say = "A cut hedge along points.", size = { 20, 4, 2.4 }, line = true, folder = "Plants", options = { high = "height (3.6)", wide = "width (2.4)" },
	make = function(pen: any, o: any, w: any)
		local random = pen.random
		local points = o.points or { o.from or { o.x or 0, o.z or 0 }, o.to or { (o.x or 0) + 20, o.z or 0 } }
		local high, wide = o.high or 3.6, o.wide or 2.4
		for i = 1, #points - 1 do
			local a, b = points[i], points[i + 1]
			local dx, dz = b[1] - a[1], b[2] - a[2]
			local long = math.sqrt(dx * dx + dz * dz)
			local n = math.max(1, math.floor(long / 5 + 0.5))
			for k = 1, n do
				local t = (k - 0.5) / n
				local x, z = a[1] + dx * t, a[2] + dz * t
				local y = w:height(x, z) or 0
				pen:form("clump", wide * 1.5 * random:number(0.94, 1.06), high * random:number(1.1, 1.25), long / n + 2.4, x, y + high * 0.42, z, "leaf~", { ry = math.deg(math.atan2(dx, dz)), name = "Hedge" })
			end
		end
	end,
}

Plants.planter = {
	say = "A long box with bushes and flowers for streets and squares.", size = { 9, 3.6, 3.4 }, folder = "Plants", options = { w = "width (8.6)" },
	make = function(pen: any, o: any)
		local random, w = pen.random, o.w or 8.6
		pen:box(w, 1.7, 3.2, 0, 0, 0, "base")
		pen:box(w + 0.4, 0.35, 3.6, 0, 1.5, 0, "stone")
		pen:box(w - 0.6, 0.2, 2.6, 0, 1.75, 0, "soil")
		local n = math.max(3, math.floor(w / 1.5))
		for i = 1, n do
			local s = random:number(1.5, 2.2)
			clump(pen, s * 1.4, s * 1.1, -w / 2 + (i - 0.5) * w / n, 2.4, random:number(-0.3, 0.3), "leaf~")
			if i % 2 == 0 then
				pen:bar(0.5, 0.5, 0.5, -w / 2 + (i - 0.4) * w / n, 3.4, random:number(0, 0.9), "flower~", { rx = 45, ry = 20, pass = true, name = "Flower" })
			end
		end
	end,
}

Plants["grow-box"] = {
	say = "A white box with rows of green under a lamp.", size = { 9, 6.4, 4 }, folder = "Plants", options = { light = "false: no light" },
	make = function(pen: any, o: any)
		local random = pen.random
		pen:box(8.6, 1.9, 3.6, 0, 0, 0, "wall")
		pen:box(8.8, 0.35, 3.8, 0, 0.5, 0, "accent2")
		pen:box(8, 0.2, 3, 0, 1.85, 0, "soil")
		for i = 1, 6 do
			for k = -1, 1, 2 do
				local s = random:number(0.9, 1.4)
				clump(pen, s * 1.3, s * 1.1, -4.2 + i * 1.2, 2.4, k * 0.7, if (i + k) % 3 == 0 then "leaf2~" else "leaf~")
			end
		end
		for _, x in { -4, 4 } do
			pen:box(0.3, 4.6, 0.3, x, 1.8, -1.6, "trim")
			pen:box(0.3, 0.3, 1.8, x, 6.16, -0.8, "trim")
		end
		local lamp = pen:box(8.2, 0.25, 0.7, 0, 5.9, 0, "glow", { name = "Lamp", pass = true })
		if o.light ~= false then
			pen:light(lamp, "Surface", { brightness = 1.6, range = 8, angle = 120, face = "Bottom" })
		end
	end,
}

Plants.tuft = {
	say = "A loose tuft of long grass.", size = { 2, 2, 2 }, vary = 0.3, free = true, sink = 0.12, pass = true, folder = "Plants", options = { look = "look of the blades (leaf2+)" },
	make = function(pen: any, o: any)
		pen:form("reed", 2, 1.9, 1.9, 0, 0.95, 0, o.look or "leaf2~+", { pass = true, name = "Grass", CastShadow = false })
	end,
}

Plants.lavender = {
	say = "A few tall flower spikes in violet with grass at their foot.", size = { 2, 3.4, 2 }, vary = 0.2, free = true, sink = 0.1, pass = true, folder = "Plants", options = { look = "look of the flowers (a soft violet)", n = "how many spikes (5)" },
	make = function(pen: any, o: any)
		local random = pen.random
		local look, quiet = o.look or "#9A7BB4", { pass = true, name = "Flower", CastShadow = false }
		for i = 1, o.n or 5 do
			local p = pen:at(0, 0, 0, i * 137, random:number(5, 20))
			local h = random:number(1.7, 2.6)
			p:box(0.1, h, 0.1, 0, 0, 0.3, "leaf~", { pass = true, name = "Stem", CastShadow = false })
			for k = 0, 1 do
				p:bar(0.27 - k * 0.1, 0.72, 0.27 - k * 0.1, 0, h + k * 0.58, 0.3, if k == 1 then look .. "+" else look, { ry = k * 45, pass = true, name = "Flower", CastShadow = false })
			end
		end
		pen:form("reed", 1.5, 1.2, 1.5, 0, 0.6, 0, "leaf~", quiet)
	end,
}

Plants["old-tree"] = {
	say = "A broad old tree: a bent trunk with roots, branches that reach out, a crown in layers one can stand under.", size = { 28, 28, 28 }, stem = 2.4, vary = 0.08, free = true, sink = 0.2, folder = "Plants",
	options = { leaf = "look of the leaves (leaf)", clumps = "clumps in the crown (10)" },
	make = function(pen: any, o: any)
		local random = pen.random
		local leaf = o.leaf or "leaf"
		local lx, lz = random:number(-1.4, 1.4), random:number(-1.4, 1.4)
		local trunk = { { 0, -1, 0 }, { lx * 0.3, 5, lz * 0.3 }, { lx, 11, lz } }
		for i = 1, 2 do
			for q = 0, 1 do
				pen:beam(trunk[i], trunk[i + 1], 3.5 - i * 0.6, 3.5 - i * 0.6, "trunk", { more = 0.9 + q * 0.1, rx = q * 45, name = "Trunk" })
			end
		end
		for i = 0, 4 do
			pen:at(0, 0, 0, i * 72 + 10):beam({ 0, 2, 0.7 }, { 0, -0.7, 3 }, 1.5, 1.3, "trunk", { name = "Root" })
		end
		for _, b in { { 6.5, 14, 1.5 }, { -5.8, 14.4, -2.6 }, { -1, 14.4, 6 } } do
			pen:beam({ lx * 0.7, 8.4, lz * 0.6 }, b, 1.3, 1.2, "trunk", { more = 0.6, name = "Branch" })
		end
		local n = o.clumps or 10
		local low = math.floor(n * 0.62)
		for i = 1, n do
			local a, far, y, s, look
			if i <= low then
				a, far, y, s, look = i * 360 / low + random:number(-12, 12), 7.2, 12 + (i % 2) * 1.6, random:number(10.4, 12.6), if i % 2 == 0 then leaf else leaf .. "-"
			else
				a, far, y, s, look = i * 137, if i == n then 0.5 else 3.6, 16.4 + (i - low) * 0.8, random:number(9.6, 11.6), leaf .. "+"
			end
			pen:form("clump", s, s * 0.7, s * 0.94, lx + math.sin(math.rad(a)) * far, y + s * 0.35, lz + math.cos(math.rad(a)) * far, look, leaves({ ry = random:number(0, 360), shape = i % 2 + 1 }))
		end
	end,
}

Plants.flowers = {
	say = "A small patch of flowers in one or two colours.", size = { 5, 1.6, 5 }, vary = 0.2, free = true, pass = true, folder = "Plants", options = { n = "how many (5)", look = "look of the flowers (flower)" },
	make = function(pen: any, o: any, w: any)
		local random = pen.random
		local a, b = pen:look((o.look or "flower") .. "~"), pen:look((o.look or "flower") .. "~")
		for i = 1, o.n or 5 do
			local t, r = random:number(0, 6.28), random:number(0.2, 2.4)
			local x, z = math.cos(t) * r, math.sin(t) * r
			local h = random:number(0.6, 1.3)
			pen:box(0.12, h, 0.12, x, 0, z, "leaf~", { pass = true, name = "Stem" })
			pen:bar(0.72, 0.22, 0.72, x, h, z, if i % 3 == 0 then b else a, { ry = random:number(0, 90), rx = random:number(-22, 22), pass = true, name = "Flower" })
			if i <= 2 then
				pen:bar(0.26, 0.3, 0.26, x, h + 0.04, z, "gold", { pass = true, name = "Flower" })
			end
		end
	end,
}

Plants["toy-flowers"] = {
	say = "Three big toy flowers.", size = { 4, 3, 3 }, vary = 0.2, free = true, pass = true, folder = "Plants", options = {},
	make = function(pen: any)
		local random = pen.random
		for i, p in { { 0, 2.4, 0 }, { 1.5, 1.7, 0.7 }, { -1.2, 1.4, 1 } } do
			local look = pen:look("flower~")
			pen:box(0.3, p[2], 0.3, p[1], 0, p[3], "leaf", { pass = true, name = "Stem" })
			local h = pen:at(p[1], p[2], p[3], random:number(-30, 30), 40)
			for k = 0, 1 do
				h:bar(1.5, 0.3, 0.6, 0, 0, 0, look, { ry = k * 90, pass = true, name = "Flower" })
			end
			h:bar(0.6, 0.5, 0.6, 0, 0.08, 0, "gold", { pass = true, name = "Flower" })
		end
	end,
}

Plants.mushrooms = {
	say = "Mushrooms, the large one glows a little.", size = { 4, 3, 4 }, vary = 0.3, free = true, pass = true, folder = "Plants", options = { glow = "false: plain red ones", light = "true: they light the ground" },
	make = function(pen: any, o: any)
		local random = pen.random
		local cap = if o.glow == false then "cloth" else "glow2"
		local lamp
		for i, s in { 1, 0.6, 0.42 } do
			local a = i * 100
			local p = pen:at(0, 0, 0, a):at(0, 0, if i == 1 then 0 else random:number(1, 1.8), 0, random:number(-8, 8), random:number(-8, 8)):sized(s)
			p:pole(1.7, 0.6, 0, 0, 0, "paper", { pass = true, name = "Stem" })
			local top = p:egg(2.4, 1.3, 2.4, 0, 1.9, 0, cap, { pass = true, Transparency = if cap == "glow2" then 0.1 else 0 })
			if i == 1 then
				p:pole(0.14, 1.9, 0, 1.6, 0, "paper", { pass = true })
			end
			lamp = lamp or top
		end
		if o.light then
			pen:light(lamp, "Point", { brightness = 0.9, range = 11 })
		end
	end,
}

Plants.stump = {
	say = "A tree stump with an axe in it or mushrooms at its foot.", size = { 4, 4, 4 }, free = true, sink = 0.3, folder = "Plants", options = { axe = "true: an axe sticks in it" },
	make = function(pen: any, o: any)
		local random = pen.random
		pen:pole(2, 3, 0, 0, 0, "trunk")
		pen:pole(0.12, 2.5, 0, 2, 0, "plank", { pass = true })
		for i = 1, 4 do
			pen:at(0, 0, 0, i * 90 + random:number(-20, 20)):bar(0.9, 1.3, 1.7, 0, 0.4, 1.4, "trunk", { rx = 34, pass = true, name = "Root" })
		end
		if o.axe or (o.axe == nil and random:chance(0.35)) then
			local p = pen:at(0.3, 2.3, 0, random:number(0, 360), 38)
			p:box(0.3, 3.4, 0.3, 0, 0, 0, "wood", { pass = true })
			p:box(0.35, 0.8, 1.4, 0, -0.1, 0.4, "metal", { pass = true })
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- rocks

local function boulder(pen: any, s: number, look: string)
	local random = pen.random
	pen:form("rock", s * 1.05, s * 0.8, s * 0.95, 0, s * 0.26, 0, look, { ry = random:number(0, 360), rx = random:number(-8, 8), rz = random:number(-8, 8), name = "Rock" })
end

Plants.rock = {
	say = "A rock with a smaller one beside it, moss on top when it is damp.", size = { 7, 4, 6 }, vary = 0.35, free = true, sink = 0.5, folder = "Plants",
	options = { s = "size (4)", moss = "true: moss on top" },
	make = function(pen: any, o: any)
		local random, s = pen.random, o.s or 4
		boulder(pen, s, "rock")
		boulder(pen:at(s * 0.72, 0, s * 0.3, 70), s * 0.5, "rock~")
		if random:chance(0.5) then
			boulder(pen:at(-s * 0.5, 0, s * 0.62, 20), s * 0.3, "rock~")
		end
		if o.moss then
			pen:form("clump", s * 0.66, 0.9, s * 0.56, -s * 0.05, s * 0.58, 0, "moss", { rx = random:number(-10, 10), rz = random:number(-10, 10), ry = 20, pass = true, name = "Moss" })
		end
	end,
}

Plants.boulders = {
	say = "A group of large rocks to climb on or to hide something.", size = { 18, 10, 14 }, vary = 0.2, free = true, sink = 1, folder = "Plants", options = { s = "size of the largest (10)" },
	make = function(pen: any, o: any)
		local random, s = pen.random, o.s or 10
		boulder(pen, s, "rock")
		boulder(pen:at(s * 0.7, 0, s * 0.2, 60), s * 0.66, "rock~")
		boulder(pen:at(-s * 0.62, 0, s * 0.3, 20), s * 0.52, "rock~")
		boulder(pen:at(s * 0.1, 0, s * 0.72, 140), s * 0.36, "rock~")
	end,
}

Plants["rock-spire"] = {
	say = "A tall leaning rock needle, good at the edge of a view.", size = { 12, 34, 12 }, vary = 0.2, free = true, sink = 1.5, folder = "Plants", options = { high = "height (32)" },
	make = function(pen: any, o: any)
		local random, high = pen.random, o.high or 32
		local y, s = 0, high * 0.36
		local at = pen
		for i = 1, 5 do
			local h = high * (0.32 - i * 0.03)
			at = at:at(random:number(-0.6, 0.6), 0, random:number(-0.6, 0.6), random:number(20, 60), 0, random:number(-3, 5))
			at:box(s, h + 1.5, s * random:number(0.8, 1), 0, y, 0, "rock~", { rx = random:number(-4, 4), name = "Rock" })
			if i <= 3 then
				at:box(s * 0.5, h * 0.7, s * 0.5, s * 0.5, y, s * 0.2, "rock~-", { rz = random:number(4, 12), name = "Rock" })
			end
			y += h * 0.82
			s *= 0.76
		end
	end,
}

Plants["toy-rock"] = {
	say = "A toy rock with a small one beside it.", size = { 6, 4, 5 }, vary = 0.3, free = true, folder = "Plants", options = {},
	make = function(pen: any)
		boulder(pen, 4.6, "rock")
		boulder(pen:at(3, 0, 1.4), 2.4, "rock~")
	end,
}

-- ----------------------------------------------------------------------------------------------- fields and ponds

local CROP: { [string]: (pen: any, grown: number) -> () } = {
	wheat = function(pen: any, grown: any)
		local random = pen.random
		for _ = 1, 3 do
			local h = 0.7 + 2.5 * grown
			local x, z = random:number(-0.6, 0.6), random:number(-0.6, 0.6)
			pen:box(0.14, h, 0.14, x, 0, z, if grown > 0.7 then "hay~" else "crop~", { rx = random:number(-7, 7), rz = random:number(-7, 7), pass = true })
			if grown > 0.5 then
				pen:bar(0.34, 0.95, 0.34, x, h + 0.2, z, if grown > 0.7 then "hay~+" else "crop~+", { rx = random:number(-9, 9), pass = true, name = "Ear" })
			end
		end
	end,
	cabbage = function(pen: any, grown: any)
		local s = 0.5 + 1.5 * grown
		for i = 1, 3 do
			pen:at(0, 0, 0, i * 120):bar(s, s * 0.14, s * 0.9, 0, s * 0.24, s * 0.36, "crop~", { rx = -32, pass = true, name = "Leaf" })
		end
		if grown > 0.4 then
			pen:egg(s * 0.8, s * 0.72, s * 0.8, 0, s * 0.36, 0, "leaf2~", { pass = true, name = "Cabbage" })
		end
	end,
	pumpkin = function(pen: any, grown: any)
		local s = 0.5 + 2 * grown
		pen:egg(s, s * 0.76, s, 0, s * 0.33, 0, if grown > 0.5 then "accent~" else "crop~", { pass = true, name = "Pumpkin" })
		pen:box(0.2, s * 0.3, 0.2, 0, s * 0.62, 0, "leaf-", { rz = 14, pass = true })
		pen:bar(1.3, 0.1, 1.1, -0.8, 0.34, 0.5, "crop~", { rz = 12, ry = 30, pass = true, name = "Leaf" })
	end,
	corn = function(pen: any, grown: any)
		local h = 1 + 5 * grown
		pen:box(0.3, h, 0.3, 0, 0, 0, "crop", { pass = true })
		for i = 1, 4 do
			pen:at(0, h * (0.25 + i * 0.15), 0, i * 100):bar(0.3, 0.08, 1.7, 0, 0.3, 0.7, "crop~", { rx = -28, pass = true, name = "Leaf" })
		end
		if grown > 0.7 then
			pen:bar(0.5, 1.2, 0.5, 0.3, h * 0.55, 0.2, "gold", { rz = -16, pass = true, name = "Cob" })
		end
	end,
	carrot = function(pen: any, grown: any)
		for i = 1, 4 do
			pen:at(0, 0, 0, i * 90):bar(0.14, 0.5 + grown, 0.4, 0, 0.3 + grown * 0.4, 0.2, "crop~", { rx = 18, pass = true, name = "Leaf" })
		end
		if grown > 0.6 then
			pen:pole(0.4, 0.55, 0, -0.1, 0, "accent", { pass = true, name = "Carrot" })
		end
	end,
}

Plants.field = {
	say = "A field with rows of crops in one of four stages.", size = { 18, 6, 14 }, folder = "Plants", flat = 5,
	options = { w = "width (18)", d = "depth (14)", crop = "wheat, cabbage, pumpkin, corn or carrot (wheat)", stage = "1 to 4, 4 is ripe (4)", gap = "studs between plants (2)", border = "false: no boards around it" },
	make = function(pen: any, o: any)
		local random = pen.random
		local w, d = o.w or 18, o.d or 14
		-- large fields get larger plants instead of more of them: about seventy are enough to read as a field
		local gap = o.gap or math.max(if o.crop == "pumpkin" then 3.4 else 2.2, math.sqrt(w * d / 64))
		local grown = ({ 0.12, 0.42, 0.72, 1 })[o.stage or 4]
		local crop = CROP[o.crop or "wheat"] or CROP.wheat
		if o.border ~= false then
			for _, s in { -1, 1 } do
				pen:box(w + 1, 0.9, 0.5, 0, -0.3, s * (d / 2 + 0.25), "wood")
				pen:box(0.5, 0.9, d, s * (w / 2 + 0.25), -0.3, 0, "wood")
			end
		end
		local rows = math.max(1, math.floor(d / gap))
		local cols = math.max(1, math.floor(w / gap))
		pen:box(w, 0.5, d, 0, -0.3, 0, "soil", { name = "Soil" })
		for r = 1, rows do
			local z = -d / 2 + (r - 0.5) * d / rows
			pen:box(w - 0.6, 0.3, d / rows * 0.55, 0, 0.12, z, "soil+")
			for c = 1, cols do
				local x = -w / 2 + (c - 0.5) * w / cols
				crop(pen:at(x + random:number(-0.2, 0.2), 0.35, z, random:number(0, 360)):sized(math.max(1, math.sqrt(gap / 2.4))), math.min(1, grown * random:number(0.82, 1.1)))
			end
		end
	end,
}

Plants.reeds = {
	say = "Reeds for the edge of water.", size = { 5, 5, 5 }, vary = 0.25, free = true, sink = 0.8, pass = true, folder = "Plants", options = {},
	make = function(pen: any)
		local random = pen.random
		for i = 1, 8 do
			local x, z, h = random:number(-1.9, 1.9), random:number(-1.9, 1.9), random:number(3, 5.4)
			pen:box(0.16, h, 0.16, x, 0, z, "leaf~", { rx = random:number(-6, 6), rz = random:number(-6, 6), pass = true, name = "Reed" })
			if i % 2 == 0 then
				pen:pole(1.1, 0.36, x, h - 0.6, z, "wood-", { pass = true, name = "Reed" })
			end
		end
	end,
}

Plants["lily-pads"] = {
	say = "Lily pads with a flower, to lie on water: give y.", size = { 8, 0.6, 8 }, free = true, pass = true, folder = "Plants", options = {},
	make = function(pen: any)
		local random = pen.random
		for i = 1, 6 do
			local a, r = i * 60 + random:number(-20, 20), random:number(1, 3.6)
			local d = random:number(1.2, 2.3)
			local p = pen:at(0, 0, 0, a)
			p:pole(0.1, d, 0, 0, r, "leaf~", { pass = true })
			if i == 2 or i == 5 then
				for k = 0, 1 do
					p:bar(0.9, 0.35, 0.4, 0, 0.3, r, "flower", { ry = k * 60, pass = true, name = "Flower" })
				end
			end
		end
	end,
}

Plants.vines = {
	say = "Leaves that climb a wall: put them in front of it.", size = { 6, 9, 1 }, pass = true, folder = "Plants", options = { w = "width (6)", h = "height (9)" },
	make = function(pen: any, o: any)
		local random, w, h = pen.random, o.w or 6, o.h or 9
		for i = 1, math.floor(w * h / 5) do
			local t = random:number() ^ 1.5
			local s = random:number(0.8, 1.7)
			pen:bar(s, s, 0.35, random:number(-w / 2, w / 2) * (1 - t * 0.5), 0.4 + t * h, 0.12, "leaf~", { rz = random:number(0, 90), rx = random:number(-14, 14), pass = true, name = "Leaves" })
		end
	end,
}

return Plants

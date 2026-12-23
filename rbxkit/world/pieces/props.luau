--!strict
-- @part world/pieces/props | things to stand around: crates, barrels, benches, tables, beds, stalls, carts, signs, fires, chests, wells | needs world/pen
--
-- Each piece is a table: say (one sentence), size { wide, high, deep }, options, folder, and make(pen, o, w).
-- The pen stands on the ground in the middle of the piece and looks to +z, where the visitor comes from.
-- Measures: seat 1.8 to 2, table 2.8 to 3.2, counter 3.2, barrel 4 x 4.4 (data/measures.json).

local roblox: any = require("@lune/roblox")
local Shared = require("./shared")
local Color3, NumberRange, Vector2 = roblox.Color3 :: any, roblox.NumberRange :: any, roblox.Vector2 :: any
local framed, sequence = Shared.framed, Shared.sequence

local Props: { [string]: any } = {}

-- ----------------------------------------------------------------------------------------------- boxes and barrels

local function crate(pen: any, s: number)
	pen:box(s * 0.92, s * 0.92, s * 0.92, 0, s * 0.04, 0, "plank")
	pen:box(s, s * 0.13, s, 0, 0, 0, "wood")
	pen:box(s, s * 0.13, s, 0, s * 0.87, 0, "wood")
	for _, x in { -1, 1 } do
		for _, z in { -1, 1 } do
			pen:box(s * 0.13, s * 0.76, s * 0.13, x * s * 0.435, s * 0.12, z * s * 0.435, "wood")
		end
	end
	pen:bar(s * 0.12, s * 0.98, s * 0.05, 0, s / 2, s * 0.47, "wood", { rz = 45 })
	pen:bar(s * 0.12, s * 0.98, s * 0.05, 0, s / 2, -s * 0.47, "wood", { rz = -45 })
end

Props.crate = {
	say = "A wooden box with a frame and one brace.", size = { 3.6, 3.6, 3.6 }, vary = 0.1, lazy = 25,
	options = { s = "edge length (3.6)" },
	make = function(pen: any, o: any)
		crate(pen, o.s or 3.6)
	end,
}

Props.crates = {
	say = "Three to five boxes of different size, one of them on top.", size = { 9, 7, 7 }, lazy = 40,
	options = { n = "3 to 6 boxes" },
	make = function(pen: any, o: any)
		local random = pen.random
		crate(pen:at(0, 0, 0, random:number(-8, 8)), 4)
		crate(pen:at(-3.9, 0, random:number(-0.6, 0.8), random:number(8, 30)), 3)
		crate(pen:at(0.3, 4, -0.2, random:number(18, 40)), 2.8)
		if (o.n or 4) > 3 then
			crate(pen:at(3.4, 0, 1.4, random:number(-40, -15)), 2.3)
		end
		if (o.n or 4) > 4 then
			crate(pen:at(-1.4, 0, 3.6, random:number(20, 60)), 2)
		end
	end,
}

local function barrel(pen: any, lid: string?)
	pen:pole(1.3, 3.0, 0, 0, 0, "plank")
	pen:pole(1.9, 3.5, 0, 1.2, 0, "plank")
	pen:pole(1.3, 3.0, 0, 3.0, 0, "plank")
	pen:pole(0.32, 3.62, 0, 1.0, 0, "dark")
	pen:pole(0.32, 3.62, 0, 2.95, 0, "dark")
	pen:pole(0.12, 2.6, 0, 4.24, 0, lid or "wood")
end

Props.barrel = {
	say = "A barrel with two iron rings.", size = { 3.6, 4.4, 3.6 }, vary = 0.07, free = true,
	options = { full = "a look for what is inside: fish, water, apples (accent)" },
	make = function(pen: any, o: any)
		barrel(pen, o.full)
	end,
}

Props.barrels = {
	say = "Two standing barrels and one that lies in front of them.", size = { 9, 5, 8 }, lazy = 60, options = {},
	make = function(pen: any)
		barrel(pen:at(-1.9, 0, 0))
		barrel(pen:at(1.8, 0, -0.7, 30):sized(0.86))
		barrel(pen:at(1.2, 1.45, 3.4, 65, 90):sized(0.82))
	end,
}

local function sack(pen: any, look: string)
	pen:form("clump", 2.5, 2.3, 2.2, 0, 0.95, 0, look, { name = "Sack" })
	pen:pole(0.5, 0.8, 0, 1.85, 0, look, { pass = true })
	pen:pole(0.25, 1, 0, 1.95, 0, "wood", { pass = true })
	pen:pyramid(1.5, 0.9, 1.3, 0, 2.2, 0, look, { rx = 180, pass = true })
end

Props.sacks = {
	say = "Three full sacks that lean on each other.", size = { 5, 3, 4 }, lazy = 60, options = {},
	make = function(pen: any)
		sack(pen:at(-1.1, 0, 0, 20), "rope")
		sack(pen:at(1.1, 0, -0.2, 80, 0, -6), "rope-")
		sack(pen:at(0.1, 0, 1.5, 140, 14):sized(0.85), "rope+")
	end,
}

Props.hay = {
	say = "Two bales of hay, one across the other.", size = { 7, 5, 5 }, lazy = 40, options = { n = "1 or 2" },
	make = function(pen: any, o: any)
		local function bale(p: any)
			p:box(5.4, 2.6, 2.9, 0, 0, 0, "hay")
			p:box(0.28, 2.7, 3, -1.4, -0.03, 0, "wood", { pass = true })
			p:box(0.28, 2.7, 3, 1.4, -0.03, 0, "wood", { pass = true })
		end
		bale(pen)
		if (o.n or 2) > 1 then
			bale(pen:at(0.4, 2.6, -0.1, 78))
		end
	end,
}

Props["wood-pile"] = {
	say = "Cut logs in a neat stack between two posts.", size = { 9, 5, 4 }, lazy = 10, options = {},
	make = function(pen: any)
		local random = pen.random
		for _, x in { -4.1, 4.1 } do
			pen:box(0.5, 4.6, 0.5, x, 0, 0, "wood")
		end
		for row = 0, 3 do
			for i = 0, 6 - row % 2 do
				local d = random:number(0.95, 1.15)
				pen:tube({ -3.4 + i * 1.12 + (row % 2) * 0.56, 0.55 + row * 0.95, -1.7 + random:number(-0.15, 0.15) }, { -3.4 + i * 1.12 + (row % 2) * 0.56, 0.55 + row * 0.95, 1.7 + random:number(-0.15, 0.15) }, d, if (i + row) % 3 == 0 then "plank~" else "trunk~", { pass = true })
			end
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- to sit, to eat, to sleep

Props.bench = {
	say = "A bench with a back, 8 studs wide.", size = { 8, 4, 2.6 }, options = { plain = "true: without a back" },
	make = function(pen: any, o: any)
		for _, x in { -3, 3 } do
			pen:box(0.6, 1.6, 2, x, 0, 0, "wood")
			if not o.plain then
				pen:bar(0.5, 2.6, 0.4, x, 2.7, -1.05, "wood", { rx = -10 })
			end
		end
		pen:box(8, 0.35, 0.95, 0, 1.6, 0.5, "plank~")
		pen:box(8, 0.35, 0.95, 0, 1.6, -0.5, "plank~")
		if not o.plain then
			pen:bar(8, 0.8, 0.3, 0, 2.9, -1, "plank~", { rx = -10 })
			pen:bar(8, 0.8, 0.3, 0, 3.85, -1.17, "plank~", { rx = -10 })
		end
	end,
}

local function chair(pen: any)
	pen:box(2.4, 0.4, 2.2, 0, 1.8, 0, "plank")
	for _, x in { -0.95, 0.95 } do
		pen:box(0.35, 1.8, 0.35, x, 0, 0.85, "wood")
		pen:box(0.35, 4.2, 0.35, x, 0, -0.9, "wood")
	end
	pen:box(2, 0.7, 0.3, 0, 3.3, -0.9, "plank")
	pen:box(2, 0.4, 0.3, 0, 2.6, -0.9, "plank")
end

Props.chair = {
	say = "A plain wooden chair, seat 2.2 high.", size = { 2.4, 4.2, 2.4 }, options = {},
	make = function(pen: any)
		chair(pen)
	end,
}

Props.table = {
	say = "A table with chairs, plates and a candle.", size = { 10, 4, 9 }, lazy = 6,
	options = { w = "width (8)", chairs = "how many (2)", empty = "true: nothing on it", light = "true: the candle gives light" },
	make = function(pen: any, o: any)
		local w, random = o.w or 8, pen.random
		pen:box(w, 0.4, 4.4, 0, 2.7, 0, "plank")
		pen:box(w - 1, 0.4, 3.4, 0, 2.35, 0, "wood")
		for _, x in { -1, 1 } do
			for _, z in { -1, 1 } do
				pen:box(0.5, 2.7, 0.5, x * (w / 2 - 0.7), 0, z * 1.6, "wood")
			end
		end
		if not o.empty then
			for i, x in { -w / 4, w / 4 } do
				pen:pole(0.1, 1.5, x, 3.1, if i == 1 then 0.9 else -0.9, "white", { pass = true })
				pen:pole(0.7, 0.55, x + 1.2, 3.1, if i == 1 then 0.6 else -0.6, "accent", { pass = true })
			end
			pen:pole(0.18, 0.9, 0, 3.1, 0, "metal", { pass = true })
			pen:pole(0.9, 0.3, 0, 3.2, 0, "white", { pass = true })
			local flame = pen:ball(0.3, 0, 4.25, 0, "glow", { pass = true, name = "Flame" })
			if o.light then
				pen:light(flame, "Point", { brightness = 0.7, range = 9 })
			end
		end
		local n = o.chairs or 2
		for i = 1, n do
			local front = i % 2 == 1
			local x = if n > 2 then ((i - 1) // 2 - (n // 2 - 1) / 2) * (w / (n // 2)) else (if front then -0.8 else 0.8)
			chair(pen:at(x, 0, if front then 3.1 + random:number(0, 0.7) else -3.1 - random:number(0, 0.7), (if front then 180 else 0) + random:number(-14, 14)))
		end
	end,
}

Props.bed = {
	say = "A bed with a blanket and a pillow.", size = { 5, 3.6, 9 }, options = { blanket = "look of the blanket (cloth)" },
	make = function(pen: any, o: any)
		pen:box(4.8, 3.6, 0.5, 0, 0, -4.2, "wood")
		pen:box(4.8, 2.4, 0.5, 0, 0, 4.2, "wood")
		pen:box(4.4, 0.7, 8, 0, 0.8, 0, "wood")
		pen:box(4.3, 0.8, 7.9, 0, 1.4, 0, "cloth2")
		pen:box(4.6, 0.6, 5.2, 0, 1.75, 1.3, o.blanket or "cloth")
		pen:box(3.2, 0.6, 1.5, 0, 2.1, -3.1, "white")
	end,
}

Props.shelf = {
	say = "A shelf 6 wide and 9 high, full of books, jars and boxes.", size = { 6, 9, 2 }, options = { goods = "books, jars or tools (books)" },
	make = function(pen: any, o: any)
		local random = pen.random
		for _, x in { -2.85, 2.85 } do
			pen:box(0.35, 9, 1.9, x, 0, 0, "wood")
		end
		pen:box(5.6, 8.9, 0.2, 0, 0, -0.74, "wood-")
		for i = 0, 3 do
			local y = 0.4 + i * 2.75
			pen:box(5.6, 0.3, 1.8, 0, y, 0, "wood")
			if i < 3 then
				local x = -2.5
				while x < 2.2 do
					local wide = math.min(random:number(0.35, 0.9), 2.6 - x)
					local look = ({ "accent", "accent2", "gold", "cloth", "leaf", "paper" })[random:whole(1, 6)]
					if o.goods == "jars" then
						pen:pole(random:number(0.9, 1.5), 0.8, x + 0.4, y + 0.3, 0.1, look, { pass = true })
						wide = 1
					else
						pen:box(wide - 0.06, random:number(1.3, 2.1), 1.2, x + wide / 2, y + 0.3, -0.1, look .. "~", { pass = true })
					end
					x += wide + (if random:chance(0.2) then 0.5 else 0)
				end
			end
		end
	end,
}

Props.rug = {
	say = "A rug with a border.", size = { 10, 0.2, 7 }, pass = true, options = { w = "width (10)", d = "depth (7)" },
	make = function(pen: any, o: any)
		local w, d = o.w or 10, o.d or 7
		pen:box(w, 0.1, d, 0, 0, 0, "cloth", { pass = true })
		pen:box(w - 1.4, 0.06, d - 1.4, 0, 0.1, 0, "cloth2", { pass = true })
		pen:box(w - 2.2, 0.06, d - 2.2, 0, 0.15, 0, "accent2", { pass = true })
	end,
}

Props.stove = {
	say = "An open hearth of stone with a fire and a pot.", size = { 7, 9, 4 }, options = { light = "false: no light" },
	make = function(pen: any, o: any)
		pen:box(7, 1, 4, 0, 0, 0, "stone")
		for _, x in { -2.8, 2.8 } do
			pen:box(1.4, 5, 3.2, x, 1, -0.3, "stone")
		end
		pen:box(7, 1.2, 3.6, 0, 6, -0.2, "stone-")
		pen:box(5, 5, 0.6, 0, 1, -1.5, "dark")
		pen:box(5, 6, 2.6, 0, 7.2, -0.6, "stone")
		pen:tube({ -1.4, 1.28, 0 }, { 1.2, 1.5, 0.4 }, 0.6, "trunk", { pass = true })
		pen:tube({ -1.1, 1.6, 0.5 }, { 1.4, 1.28, -0.3 }, 0.6, "trunk", { pass = true })
		pen:pyramid(1.8, 2.3, 1.6, 0, 1.5, 0, "glow", { pass = true, name = "Flame" })
		local ember = pen:box(2.2, 0.4, 1.4, 0, 0.98, 0, "glow", { pass = true, name = "Ember" })
		if o.light ~= false then
			pen:light(ember, "Point", { brightness = 1.8, range = 20 })
		end
	end,
}

Props.counter = {
	say = "A shop counter with a till and things to buy.", size = { 10, 4.4, 3 }, options = { w = "width (10)" },
	make = function(pen: any, o: any)
		local w = o.w or 10
		pen:box(w, 2.9, 2.2, 0, 0, 0, "plank")
		pen:box(w + 0.6, 0.4, 3, 0, 2.9, 0, "wood")
		pen:box(w + 0.16, 0.5, 2.4, 0, 0, 0, "wood-")
		for x = -w / 2 + 1.2, w / 2 - 1, 2.6 do
			pen:box(0.3, 2.4, 0.2, x, 0.5, 1.15, "wood")
		end
		pen:box(1.8, 1.1, 1.5, w / 2 - 1.8, 3.3, 0, "dark")
		pen:bar(1.6, 0.7, 0.2, w / 2 - 1.8, 4.7, -0.3, "accent", { rx = -20 })
		for i = 0, 2 do
			pen:pole(0.9, 0.7, -w / 2 + 1.4 + i * 1.1, 3.3, 0.2, ({ "accent", "accent2", "gold" })[i + 1], { pass = true })
		end
	end,
}

Props.workbench = {
	say = "A bench with a vice, tools on the wall board and shavings below.", size = { 9, 7.5, 4 }, options = {},
	make = function(pen: any)
		for _, x in { -3.7, 3.7 } do
			pen:box(0.8, 2.8, 2.8, x, 0, 0, "wood")
		end
		pen:box(9, 0.6, 3.4, 0, 2.8, 0, "plank")
		pen:box(7, 0.3, 2.4, 0, 0.9, 0, "plank-")
		pen:box(8, 4, 0.3, 0, 3.4, -1.6, "wood-")
		for i, look in { "metal", "accent", "metal", "gold", "accent2" } do
			local x = -3 + (i - 1) * 1.5
			pen:box(0.25, 1.5, 0.2, x, 4.6, -1.35, "wood", { pass = true })
			pen:box(0.8, 0.5, 0.35, x, 6, -1.3, look, { pass = true })
		end
		pen:box(1.3, 0.9, 1.4, 3, 3.4, 1.2, "metal")
		pen:roll(1.8, 0.3, 3, 3.8, 1.98, "dark", { pass = true })
		pen:box(2.6, 0.25, 0.9, -1.6, 3.4, 0.4, "plank+", { ry = 18, pass = true })
		pen:box(1.8, 0.05, 1.4, -1.5, 0, 2.2, "plank+", { ry = 30, pass = true })
	end,
}

-- ----------------------------------------------------------------------------------------------- signs

Props.sign = {
	say = "A board with real text on two posts.", size = { 9, 7, 1 }, lazy = 5,
	options = { text = "the words", w = "width of the board (8)", h = "height of the board (3)", high = "underside of the board (3.4)", font = "another font", color = "colour of the letters", both = "true: text on both sides", glow = "brightness of glowing letters", board = "look of the board" },
	make = function(pen: any, o: any, w: any)
		local wide, tall, high = o.w or 8, o.h or 3, o.high or 3.4
		for _, x in { -1, 1 } do
			pen:box(1, high + tall + 0.7, 0.9, x * (wide / 2 - 0.7), 0, -0.55, "wood")
		end
		framed(pen:at(0, high + tall / 2, 0.1), wide, tall, o.text or w.style.names[1] or "WELCOME", o)
	end,
}

Props.signpost = {
	say = "A post with arrow boards that point to places; the boards turn to the places by themselves.", size = { 7, 10, 7 }, sink = 0.4,
	options = { to = "a list of { text, x, z }: where each board points", boards = "a list of { text, turn } instead" },
	make = function(pen: any, o: any, w: any)
		pen:box(0.8, 10, 0.8, 0, 0, 0, "wood")
		pen:pyramid(1.3, 0.9, 1.3, 0, 10, 0, "wood-")
		pen:box(1.8, 0.8, 1.8, 0, 0, 0, "rock")
		local list = {}
		for _, goal in o.to or {} do
			table.insert(list, { goal[1], math.deg(math.atan2((goal[2] or 0) - (o.x or 0), (goal[3] or 0) - (o.z or 0))) - 90 - (o.turn or 0) })
		end
		for _, board in o.boards or {} do
			table.insert(list, board)
		end
		if #list == 0 then
			list = { { w.style.names[1], 20 }, { w.style.names[2], 200 } }
		end
		for i, one in list do
			local arm = pen:at(0, 9.1 - (i - 1) * 1.7, 0, one[2] + pen.random:number(-4, 4), 0, pen.random:number(-3, 3))
			local board = arm:bar(5, 1.3, 0.35, 2.4, 0, 0.55, "board", { name = "Board" })
			arm:bar(0.92, 0.92, 0.33, 4.9, 0, 0.55, "board", { rz = 45, name = "Arrow" })
			arm:text(board, "Back", one[1], { wide = 0.86, high = 0.72 })
			arm:text(board, "Front", one[1], { wide = 0.86, high = 0.72 })
		end
	end,
}

Props["notice-board"] = {
	say = "A roofed board with pinned notes, for quests and news.", size = { 9, 9.5, 2.4 }, lazy = 8, options = { text = "the title (NEWS)" },
	make = function(pen: any, o: any)
		local random = pen.random
		for _, x in { -4, 4 } do
			pen:box(0.7, 8.7, 0.7, x, 0, 0, "wood")
		end
		pen:box(7.6, 4.4, 0.4, 0, 2.6, 0, "board")
		local head = pen:box(5, 1.1, 0.5, 0, 6.6, 0.15, "wood", { name = "Head" })
		pen:text(head, "Back", o.text or "NEWS")
		for i = 1, 6 do
			local x, y = -2.7 + ((i - 1) % 3) * 2.6, if i > 3 then 3.7 else 5.5
			local note = pen:bar(random:number(1.4, 2), random:number(1.3, 1.7), 0.08, x + random:number(-0.2, 0.2), y + random:number(-0.15, 0.15), 0.26, "paper~", { rz = random:number(-9, 9), pass = true, name = "Note" })
			pen:bar(note.Size.X * 0.7, 0.1, 0.1, x, y + 0.2, 0.3, "wood-", { pass = true })
			pen:bar(note.Size.X * 0.5, 0.1, 0.1, x - 0.15, y - 0.15, 0.3, "wood-", { pass = true })
		end
		for _, z in { -1, 1 } do
			pen:bar(10, 0.35, 1.7, 0, 8.55, z * 0.68, "roof", { rx = z * 32 })
		end
	end,
}

Props.banner = {
	say = "A long cloth on a pole, with a sign on it.", size = { 4, 14, 2 }, lazy = 8,
	options = { high = "height of the pole (13)", cloth = "look of the cloth", mark = "star, bar or none (star)" },
	make = function(pen: any, o: any)
		local high = o.high or 13
		local cloth = o.cloth or "cloth"
		pen:pole(high, 0.5, 0, 0, 0, "wood")
		pen:pole(0.7, 1.5, 0, 0, 0, "stone")
		pen:ball(0.9, 0, high + 0.3, 0, "gold")
		pen:roll(3.8, 0.4, 0, high - 0.8, 0.4, "wood")
		pen:bar(3.2, high * 0.46, 0.14, 0, high - 0.9 - high * 0.23, 0.55, cloth, { pass = true, rx = -2 })
		local foot = high - 0.9 - high * 0.46
		for _, x in { -0.8, 0.8 } do
			pen:bar(1.13, 1.13, 0.13, x, foot, 0.62, cloth, { rz = 45, pass = true })
		end
		if o.mark ~= "none" then
			for i = 0, 1 do
				pen:bar(1.5, 1.5, 0.12, 0, high - 0.9 - high * 0.2, 0.7, "cloth2", { rz = i * 45, pass = true })
			end
		end
		pen:bar(3.2, 0.3, 0.3, 0, foot + 0.9, 0.6, "cloth2", { pass = true })
	end,
}

Props.bunting = {
	say = "A rope with little flags between two points.", size = { 20, 2, 1 }, line = true, air = true, pass = true,
	options = { from = "{ x, y, z }", to = "{ x, y, z }", sag = "how deep it hangs (2)" },
	make = function(pen: any, o: any)
		local a, b = o.from or { -10, 12, 0 }, o.to or { 10, 12, 0 }
		local long = math.sqrt((b[1] - a[1]) ^ 2 + (b[3] - a[3]) ^ 2)
		local n = math.max(4, math.floor(long / 4))
		local points = pen:rope(a, b, o.sag or 2, n, 0.12, "rope")
		local turn = math.deg(math.atan2(b[1] - a[1], b[3] - a[3])) - 90
		for i = 1, n do
			for k = 1, 2 do
				local t = (k - 0.5) / 2
				local x, y, z = points[i][1] + (points[i + 1][1] - points[i][1]) * t, points[i][2] + (points[i + 1][2] - points[i][2]) * t, points[i][3] + (points[i + 1][3] - points[i][3]) * t
				pen:bar(0.95, 0.95, 0.08, x, y - 0.55, z, ({ "cloth", "cloth2", "accent2", "gold" })[(i * 2 + k) % 4 + 1], { ry = turn, rz = 45, pass = true, name = "Flag" })
			end
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- market, travel, camp

local GOODS = {
	fruit = { "accent", "gold", "leaf2", "accent2" }, fish = { "metal", "accent2", "metal", "stone" }, potions = { "glow2", "accent", "leaf2", "glow" },
	bread = { "plank", "gold", "wood", "plank" }, toys = { "accent", "accent2", "gold", "leaf3" },
}

Props.stall = {
	say = "A market stall with a striped roof, full crates, shelves and a name.", size = { 15, 14, 11 }, lazy = 4,
	options = { text = "name on the board", goods = "fruit, fish, potions, bread or toys (fruit)", light = "true: a lamp under the roof" },
	make = function(pen: any, o: any, w: any)
		local random = pen.random
		local goods: any = GOODS[o.goods or "fruit"] or GOODS.fruit
		pen:box(14.4, 0.4, 8.6, 0, 0, 0, "plank")
		for _, x in { -6.6, 6.6 } do
			pen:box(0.7, 9.6, 0.7, x, 0, 3.6, "wood")
			pen:box(0.7, 11.8, 0.7, x, 0, -3.6, "wood")
		end
		pen:box(12.6, 7.4, 0.4, 0, 0.4, -3.7, "plank-")
		for _, x in { -3.1, 3.1 } do -- the back is seen too: battens, a cloth with the mark of the owner
			pen:box(0.6, 7.6, 0.3, x, 0.4, -4, "wood")
		end
		pen:box(12.8, 0.5, 0.3, 0, 7, -4.04, "wood")
		pen:bar(3.6, 4.6, 0.12, 0, 4.7, -4.14, "cloth", { pass = true, name = "Cloth" })
		pen:bar(1.7, 1.7, 0.1, 0, 4.9, -4.24, "cloth2", { rz = 45, pass = true, name = "Cloth" })
		pen:box(13.4, 2.8, 1.5, 0, 0.4, 2.9, "plank")
		pen:box(14.4, 0.4, 2.6, 0, 3.2, 2.9, "wood")
		pen:box(13.6, 0.5, 1.7, 0, 0.4, 2.95, "wood-")
		for i = 0, 7 do -- striped roof; its front edge hangs down in scallops
			local x = -7 + i * 2
			local look = if i % 2 == 0 then "cloth" else "cloth2"
			pen:bar(2, 0.25, 10.6, x, 11, 0.7, look, { rx = 13, name = "Awning" })
			pen:bar(2, 1.2, 0.25, x, 9.28, 5.85, look, { name = "Awning", pass = true })
			pen:pole(0.25, 2, x, 8.56, 5.72, look, { rx = 90, name = "Awning", pass = true })
		end
		for i, y in { 3.2, 5.8 } do
			pen:box(12, 0.3, 1.6, 0, y, -2.7, "wood")
			for k = -4, 4 do
				local look = goods[(k + i * 3) % 4 + 1]
				if (k + i) % 2 == 0 then
					pen:pole(1.2, 0.8, k * 1.3, y + 0.3, -2.7, look, { pass = true })
				else
					pen:box(1, 0.9, 1, k * 1.3, y + 0.3, -2.7, look, { ry = random:number(-20, 20), pass = true })
				end
			end
		end
		for i, x in { -5.2, -2.6, 0, 2.6 } do -- sloping crates on the counter
			local c = pen:at(x, 3.6, 3, 0, 12)
			c:box(2.3, 0.7, 2.1, 0, 0, 0, "plank~")
			for k = 0, 5 do
				c:ball(0.72, -0.7 + (k % 3) * 0.7, 0.85, -0.4 + (k // 3) * 0.75, goods[i] .. "~", { pass = true })
			end
		end
		pen:box(0.5, 0.5, 0.5, 5.4, 3.6, 3, "dark")
		pen:bar(2, 0.1, 0.3, 5.4, 4.7, 3, "gold", { pass = true })
		pen:box(0.15, 0.9, 0.15, 5.4, 4, 3, "gold", { pass = true })
		for _, x in { -3.2, 3.2 } do
			pen:box(0.4, 2.2, 0.3, x, 10.2, 2.95, "wood", { pass = true })
		end
		framed(pen:at(0, 13, 3, 0, -4), 8.4, 2.1, o.text or w.style.names[2] or "MARKET", o)
		if o.light ~= false then
			local lamp = pen:box(0.7, 0.9, 0.7, 0, 8.9, 1.2, "glow", { name = "Lamp", pass = true })
			pen:box(0.1, 1.4, 0.1, 0, 9.8, 1.2, "dark", { pass = true })
			pen:light(lamp, "Point", { brightness = 1.4, range = 16 })
		end
	end,
}

local function wheel(pen: any, d: number)
	pen:pole(0.5, d, 0, -0.25, 0, "wood")
	pen:pole(0.56, d * 0.76, 0, -0.28, 0, "plank-")
	pen:bar(d * 0.86, 0.62, 0.3, 0, 0, 0, "wood", { pass = true })
	pen:bar(0.3, 0.62, d * 0.86, 0, 0, 0, "wood", { pass = true })
	pen:pole(0.9, 0.8, 0, -0.45, 0, "dark")
end

Props.cart = {
	say = "A two-wheeled cart with a load.", size = { 7, 6, 13 }, lazy = 20, options = { load = "hay, crates, pumpkins or none (hay)" },
	make = function(pen: any, o: any)
		local random = pen.random
		local bed = pen:at(0, 2.4, 0, 0, -4)
		bed:box(4.6, 0.4, 8, 0, 0, 0, "plank")
		for _, x in { -2.2, 2.2 } do
			bed:box(0.35, 1.5, 8, x, 0.4, 0, "plank~")
			bed:box(0.4, 0.4, 13, x * 0.8, -0.4, 2.6, "wood")
			for _, z in { -3.7, 0, 3.7 } do
				bed:box(0.45, 2, 0.45, x * 1.06, 0, z, "wood")
			end
			wheel(pen:at(x * 1.45, 2.3, -0.4, 0, 0, 90), 4.6)
		end
		bed:box(4.6, 1.5, 0.35, 0, 0.4, -3.9, "plank~")
		pen:roll(6.4, 0.5, 0, 2.3, -0.4, "wood-")
		pen:box(0.4, 2, 0.4, 0, 0, 6.6, "wood")
		local load = o.load or "hay"
		if load == "hay" then
			for i = 1, 7 do
				bed:bar(random:number(2, 3.4), random:number(1.2, 1.9), random:number(2, 3.2), random:number(-1, 1), 1.6 + i * 0.12, random:number(-2.6, 2.4), "hay~", { ry = random:number(0, 90), rz = random:number(-14, 14), pass = true })
			end
		elseif load == "crates" then
			crate(bed:at(-0.7, 0.4, -1.8, 8), 2.6)
			crate(bed:at(0.4, 0.4, 1.4, -14), 3)
		elseif load == "pumpkins" then
			for i = 1, 9 do
				local x, z = -1.3 + ((i - 1) % 3) * 1.3, -2.6 + ((i - 1) // 3) * 2
				bed:egg(1.6, 1.3, 1.6, x, 1.1, z, "accent~", { pass = true })
				bed:box(0.2, 0.5, 0.2, x, 1.6, z, "leaf", { pass = true })
			end
		end
	end,
}

Props.campfire = {
	say = "A ring of stones, crossed logs, a flame that lights the place, and smoke.", size = { 6, 4, 6 }, free = true, sink = 0.15,
	options = { seats = "how many logs to sit on around it (0)", light = "brightness (2.2)", range = "reach of the light (34)", smoke = "false: no smoke" },
	make = function(pen: any, o: any)
		local random = pen.random
		for i = 1, 9 do
			local a = i * 40 + random:number(-7, 7)
			local s = random:number(0.9, 1.4)
			pen:at(0, 0, 0, a):box(s * 1.2, s * 0.85, s, 0, 0, 2.5, "rock~", { ry = random:number(-20, 20) })
		end
		pen:pole(0.12, 4.2, 0, 0, 0, "dark")
		for i = 0, 3 do
			local p = pen:at(0, 0, 0, i * 45 + 10)
			p:tube({ -1.7, 0.3, 0 }, { 0.5, 1.5, 0 }, 0.6, "trunk~", { pass = true })
		end
		local ember = pen:pole(0.2, 1.9, 0, 0.12, 0, "glow", { name = "Ember", pass = true })
		pen:at(0, 0.4, 0, 20):pyramid(1.7, 2.7, 1.7, 0, 0, 0, "glow", { pass = true, name = "Flame" })
		pen:at(0.1, 0.4, 0.1, 62, 5):pyramid(1.1, 3.4, 1.1, 0, 0, 0, "glow+", { pass = true, name = "Flame" })
		pen:light(ember, "Point", { brightness = o.light or 2.2, range = o.range or 34, shadows = true })
		if o.smoke ~= false then
			local top = pen:box(0.4, 0.2, 0.4, 0, 3.6, 0, "dark", { Transparency = 1, pass = true, name = "Smoke source" })
			pen:make("Smoke", { Color = Color3.fromRGB(190, 186, 182), Opacity = 0.08, RiseVelocity = 5, Size = 1.5 }, top)
		end
		for i = 1, o.seats or 0 do
			local p = pen:at(0, 0, 0, i * 360 / o.seats + 25)
			p:roll(5.4, 1.7, 0, 0.75, 6.4, "trunk~", { ry = random:number(-6, 6) })
			p:roll(5.46, 1.2, 0, 0.75, 6.4, "plank", { pass = true })
		end
	end,
}

Props.tent = {
	say = "A cloth tent with an open front, ropes, a bed roll and a lamp inside.", size = { 10, 8, 11 }, lazy = 12,
	options = { cloth = "look of the cloth", light = "false: dark inside" },
	make = function(pen: any, o: any)
		local cloth = o.cloth or "cloth"
		local half, high, long = 4.4, 6.8, 9
		local pitch = math.deg(math.atan2(high, half))
		local side = math.sqrt(half * half + high * high)
		for _, x in { -1, 1 } do
			pen:bar(side + 0.5, 0.22, long, x * (half / 2 + 0.06), high / 2, 0, cloth, { rz = -x * pitch, name = "Canvas" })
			pen:bar(side * 0.3, 0.38, long + 0.12, x * (half * 0.88 + 0.06), high * 0.12, 0, "cloth2", { rz = -x * pitch, name = "Canvas" })
			-- the front opens: two flaps rolled to the side
			pen:beam({ x * 0.25, high - 0.7, long / 2 }, { x * (half - 0.5), 0.2, long / 2 + 0.5 }, 0.2, 1.1, cloth .. "-", { pass = true })
			pen:tube({ x * 0.2, high - 0.2, long / 2 }, { x * (half + 3), 0, long / 2 + 2.6 }, 0.1, "rope", { pass = true })
			pen:tube({ x * 0.2, high - 0.2, -long / 2 }, { x * (half + 3), 0, -long / 2 - 2 }, 0.1, "rope", { pass = true })
		end
		pen:gable(half * 2, high, 0.2, 0, 0, -long / 2 + 0.3, cloth .. "-")
		pen:tube({ 0, 0, long / 2 - 0.1 }, { 0, high + 0.8, long / 2 - 0.1 }, 0.35, "wood", { pass = true })
		pen:tube({ 0, high + 0.05, -long / 2 }, { 0, high + 0.05, long / 2 + 0.4 }, 0.35, "wood")
		pen:box(half * 2 - 0.6, 0.12, long - 0.4, 0, 0, 0, "cloth2-")
		pen:box(2.6, 0.5, 6.4, -1.9, 0.12, -0.6, "accent2")
		pen:roll(2.6, 0.9, -1.9, 0.7, -3.4, "white", { pass = true })
		local lamp = pen:box(0.7, 0.9, 0.7, 1.9, 0.12, -1.6, "glow", { name = "Lamp", pass = true })
		pen:box(0.9, 0.2, 0.9, 1.9, 1.02, -1.6, "dark", { pass = true })
		if o.light ~= false then
			pen:light(lamp, "Point", { brightness = 1.6, range = 15 })
		end
	end,
}

Props["log-seat"] = {
	say = "A fallen log to sit on.", size = { 7, 1.8, 2 }, free = true, options = {},
	make = function(pen: any)
		pen:roll(7, 1.8, 0, 0.8, 0, "trunk")
		pen:roll(7.06, 1.3, 0, 0.8, 0, "plank", { pass = true })
		pen:tube({ 1.6, 1.4, 0 }, { 2.6, 2.6, 0.4 }, 0.5, "trunk", { pass = true })
	end,
}

Props.well = {
	say = "A stone well with a roof, a rope and a bucket.", size = { 8, 11, 8 }, lazy = 20, sink = 0.3, options = {},
	make = function(pen: any)
		local random = pen.random
		for i = 0, 9 do
			local p = pen:at(0, 0, 0, i * 36)
			p:box(2.1, 1.35, 1.1, 0, 0, 2.7, "stone~", { ry = random:number(-3, 3) })
			p:at(0, 0, 0, 18):box(2.1, 1.35, 1.1, 0, 1.3, 2.7, "stone~", { ry = random:number(-3, 3) })
			p:box(2.2, 0.45, 1.5, 0, 2.6, 2.7, "stone+")
		end
		pen:pole(1.7, 4.7, 0, 0, 0, "dark")
		pen:pole(0.1, 4.6, 0, 1.75, 0, "glass", { Transparency = 0.2, pass = true, name = "Water" })
		for _, x in { -2.9, 2.9 } do
			pen:box(0.6, 7.3, 0.6, x, 2.8, 0, "wood")
			pen:beam({ x * 0.92, 8, 0 }, { x * 0.35, 9.3, 0 }, 0.35, 0.35, "wood")
		end
		pen:roll(6.2, 0.7, 0, 7.4, 0, "wood")
		pen:roll(1.8, 1.2, 0, 7.4, 0, "rope")
		pen:box(0.12, 2.8, 0.12, 0.5, 4.6, 0, "rope", { pass = true })
		pen:pole(1.3, 1.3, 0.5, 3.4, 0, "plank", { pass = true })
		for _, z in { -1, 1 } do
			for i = 0, 2 do
				pen:bar(8.4 - i * 0.2, 0.3, 1.7, 0, 9.95 - i * 0.86, z * (0.62 + i * 1.18), "roof~", { rx = z * 33 })
			end
		end
		pen:box(8.6, 0.4, 0.6, 0, 10.2, 0, "wood")
	end,
}

Props.fountain = {
	say = "A round fountain in three steps with running water.", size = { 24, 13, 24 }, folder = "Buildings", sink = 0.2,
	options = { r = "radius of the basin (11)", light = "false: no light in the water" },
	make = function(pen: any, o: any)
		local r = o.r or 11
		pen:pole(0.7, r * 2 + 4, 0, 0, 0, "stone")
		local n = 14
		local piece = 2 * math.pi * r / n
		for i = 1, n do
			local p = pen:at(0, 0, 0, i * 360 / n)
			p:box(piece + 0.35, 2, 1.6, 0, 0.7, r - 0.8, "stone~")
			p:box(piece + 0.6, 0.5, 2.3, 0, 2.6, r - 0.8, "stone+")
		end
		pen:pole(1.3, r * 2 - 2.2, 0, 0.7, 0, "dark")
		local pool = pen:pole(0.2, r * 2 - 2.3, 0, 1.95, 0, "glass", { Transparency = 0.25, name = "Water", pass = true })
		pen:pole(5.2, 2.6, 0, 1.5, 0, "stone")
		pen:pole(0.8, 4, 0, 3.4, 0, "stone+")
		pen:pole(0.7, 9.4, 0, 6.2, 0, "stone+")
		pen:pole(0.9, 7.6, 0, 5.4, 0, "stone")
		pen:pole(0.15, 8.4, 0, 6.85, 0, "glass", { Transparency = 0.2, name = "Water", pass = true })
		pen:pole(3, 1.5, 0, 6.6, 0, "stone")
		pen:pole(0.6, 4.4, 0, 9.4, 0, "stone+")
		pen:pole(0.12, 3.7, 0, 9.95, 0, "glass", { Transparency = 0.2, name = "Water", pass = true })
		pen:ball(1.9, 0, 11, 0, "gold")
		for i = 1, 8 do -- falling water: thin clear sheets
			local p = pen:at(0, 0, 0, i * 45)
			p:beam({ 0, 6.8, 4.6 }, { 0, 2, 5.7 }, 0.12, 1.3, "white", { Transparency = 0.55, pass = true, name = "Fall" })
			if i % 2 == 0 then
				p:beam({ 0, 9.9, 2.1 }, { 0, 7, 2.9 }, 0.1, 0.9, "white", { Transparency = 0.55, pass = true, name = "Fall" })
			end
		end
		if o.light ~= false then
			pen:light(pool, "Point", { brightness = 0.8, range = 18, color = Color3.fromRGB(170, 230, 255) })
		end
	end,
}

Props.treasure = {
	say = "An open chest full of gold that shines.", size = { 6, 5, 5 }, lazy = 20, options = { shut = "true: closed", light = "false: no shine" },
	make = function(pen: any, o: any)
		pen:box(5.6, 2.4, 3.6, 0, 0, 0, "plank")
		for _, x in { -2.4, 0, 2.4 } do
			pen:box(0.6, 2.5, 3.8, x, 0, 0, "gold")
		end
		pen:box(5.8, 0.4, 3.8, 0, 2.2, 0, "wood")
		pen:box(1, 1.2, 0.3, 0, 1.6, 1.95, "gold")
		local lid = pen:at(0, 2.6, -1.8, 0, if o.shut then 0 else -72)
		lid:box(5.6, 0.7, 3.6, 0, 0, 1.8, "plank")
		lid:box(5.4, 0.6, 2.6, 0, 0.7, 1.8, "plank")
		for _, x in { -2.34, 2.34 } do
			lid:box(0.6, 0.92, 3.8, x, -0.06, 1.8, "gold")
			lid:box(0.6, 0.7, 2.8, x, 0.7, 1.8, "gold")
		end
		if not o.shut then
			local random = pen.random
			local heap = pen:egg(5, 1.6, 3, 0, 2.3, 0, "gold", { pass = true, name = "Gold" })
			for _ = 1, 9 do
				pen:pole(0.16, 0.8, random:number(-2, 2), 2.7 + random:number(0, 0.4), random:number(-1, 1.2), "gold~", { rx = random:number(-40, 40), rz = random:number(-40, 40), pass = true, name = "Coin" })
			end
			pen:bar(0.7, 0.7, 0.7, 1.2, 3.1, 0.5, "accent2", { rx = 45, rz = 35, pass = true, name = "Gem" })
			pen:bar(0.6, 0.6, 0.6, -1.3, 3, 0.6, "accent", { rx = 45, rz = 35, pass = true, name = "Gem" })
			if o.light ~= false then
				pen:light(heap, "Point", { color = Color3.fromRGB(255, 205, 110), brightness = 1.6, range = 13 })
			end
		end
	end,
}

Props.crystal = {
	say = "A group of glowing crystals that grow out of rock.", size = { 7, 9, 7 }, vary = 0.2, free = true, sink = 0.5,
	options = { look = "glow2 or glow (glow2)", light = "brightness (1.4)", n = "how many (6)" },
	make = function(pen: any, o: any)
		local random = pen.random
		local look = o.look or "glow2"
		local first
		for i = 1, o.n or 6 do
			local big = i == 1
			local a = i * 67
			local s = if big then 1 else random:number(0.4, 0.75)
			local p = pen:at(0, 0, 0, a):at(0, 0, if big then 0 else random:number(1, 2.1), 45, 0, 0)
			local q = p:at(0, 0, 0, 0, if big then 3 else random:number(14, 34))
			local h, w = 7 * s, 1.7 * s
			local body = q:box(w, h, w, 0, -0.4, 0, look .. (if i % 2 == 0 then "+" else ""), { Transparency = 0.12, name = "Crystal" })
			q:pyramid(w, w * 1.1, w, 0, h - 0.4, 0, look .. "+", { Transparency = 0.12, name = "Crystal" })
			first = first or body
		end
		for i = 1, 5 do
			local p = pen:at(0, 0, 0, i * 72 + random:number(-20, 20))
			local s = random:number(1.2, 2.2)
			p:bar(s * 1.3, s, s, 0, 0.3, 2.3, "rock~", { rx = random:number(-20, 20), rz = random:number(-25, 25) })
		end
		pen:light(first, "Point", { brightness = o.light or 1.4, range = 20 })
	end,
}

Props.pots = {
	say = "Three clay pots with plants.", size = { 5, 5, 3 }, lazy = 40, options = {},
	make = function(pen: any)
		local random = pen.random
		for i, s in { 1, 0.75, 0.6 } do
			local p = pen:at(-1.6 + (i - 1) * 1.7, 0, if i == 2 then 0.8 else 0):sized(s)
			p:pole(1.5, 1.7, 0, 0, 0, "brick")
			p:pole(0.4, 2.1, 0, 1.4, 0, "brick+")
			for k = 1, 5 do
				p:at(0, 1.7, 0, k * 72):bar(0.35, 2.2, 0.9, 0, 0.9, 0.5, "leaf~", { rx = random:number(16, 34), pass = true })
			end
			p:ball(0.6, 0, 3.3, 0, "flower~", { pass = true })
		end
	end,
}

Props.scarecrow = {
	say = "A scarecrow with a straw hat for a field.", size = { 7, 9, 2 }, lazy = 20, options = {},
	make = function(pen: any)
		pen:box(0.5, 6.4, 0.5, 0, 0, 0, "wood")
		pen:roll(6.6, 0.45, 0, 5.4, 0, "wood", { rz = 4 })
		pen:box(2.6, 2.8, 1.2, 0, 3.1, 0, "shirt")
		for _, x in { -1, 1 } do
			pen:bar(2.2, 1.1, 1.1, x * 2.1, 5.35, 0, "shirt", { rz = x * -8 })
			for i = -1, 1 do
				pen:bar(0.8, 0.16, 0.16, x * 3.5, 5.2, i * 0.25, "hay", { rz = x * (-20 + i * 14), pass = true })
			end
		end
		pen:ball(1.7, 0, 6.9, 0, "rope")
		for _, x in { -0.35, 0.35 } do
			pen:ball(0.24, x, 7.1, 0.75, "dark", { pass = true })
		end
		pen:pole(0.22, 3.4, 0, 7.4, 0, "hay", { rx = 5 })
		pen:pole(1, 1.7, 0, 7.6, 0, "hay-", { rx = 5 })
	end,
}

Props.ladder = {
	say = "A wooden ladder that leans.", size = { 2.6, 10, 4 }, options = { high = "length (10)", lean = "degrees (16)" },
	make = function(pen: any, o: any)
		local p = pen:at(0, 0, 0, 0, -(o.lean or 16))
		local high = o.high or 10
		for _, x in { -1.1, 1.1 } do
			p:box(0.35, high, 0.35, x, 0, 0, "wood")
		end
		for y = 1, high - 0.6, 1.3 do
			p:box(2.2, 0.28, 0.28, 0, y, 0, "plank", { pass = true })
		end
	end,
}

-- Mist, fireflies and sparks use the pictures every Roblox has.
Props.fireflies = {
	say = "Slow little lights in the air.", size = { 40, 10, 40 }, folder = "Lights", air = true, pass = true,
	options = { w = "width of the cloud (40)", h = "height (9)", rate = "new lights per second (6)", color = "hex colour" },
	make = function(pen: any, o: any, w: any)
		local ground = w:height(o.x or 0, o.z or 0) or 0
		local wide, high = o.w or 40, o.h or 9
		local box = pen:box(wide, high, wide, 0, if o.y then 0 else ground + 1, 0, "glow", { Transparency = 1, pass = true, name = "Fireflies", CastShadow = false })
		pen:make("ParticleEmitter", {
			Texture = "rbxasset://textures/particles/explosion01_implosion_main.dds", Rate = o.rate or 6, Lifetime = NumberRange.new(3, 6), Speed = NumberRange.new(0.4, 1.4),
			Size = sequence({ { 0, 0 }, { 0.3, 0.55 }, { 0.7, 0.45 }, { 1, 0 } }), Transparency = sequence({ { 0, 1 }, { 0.2, 0.1 }, { 0.8, 0.2 }, { 1, 1 } }),
			Color = roblox.ColorSequence.new(Color3.fromHex(o.color or "FFD98A")), LightEmission = 1, LightInfluence = 0, Brightness = 2.5,
			SpreadAngle = Vector2.new(180, 180), Drag = 1.2, Rotation = NumberRange.new(0, 360),
		}, box)
	end,
}

Props.mist = {
	say = "Low fog that creeps over the ground.", size = { 70, 5, 70 }, folder = "Lights", air = true, pass = true,
	options = { w = "width (70)", rate = "puffs per second (5)", color = "hex colour", thick = "0 to 1, how dense (0.3)" },
	make = function(pen: any, o: any, w: any)
		local ground = w:height(o.x or 0, o.z or 0) or 0
		local wide, thick = o.w or 70, o.thick or 0.3
		local box = pen:box(wide, 1.5, wide, 0, if o.y then 0 else ground + 1, 0, "white", { Transparency = 1, pass = true, name = "Mist", CastShadow = false })
		pen:make("ParticleEmitter", {
			Texture = "rbxasset://textures/particles/smoke_main.dds", Rate = o.rate or 5, Lifetime = NumberRange.new(8, 13), Speed = NumberRange.new(0.3, 1.1),
			Size = sequence({ { 0, 9 }, { 1, 19 } }), Transparency = sequence({ { 0, 1 }, { 0.3, 1 - thick }, { 0.7, 1 - thick }, { 1, 1 } }),
			Color = roblox.ColorSequence.new(Color3.fromHex(o.color or "B9C4D6")), LightEmission = 0.1, LightInfluence = 0.8, EmissionDirection = roblox.Enum.NormalId.Top,
			SpreadAngle = Vector2.new(85, 85), RotSpeed = NumberRange.new(-6, 6), Rotation = NumberRange.new(0, 360), Acceleration = roblox.Vector3.new(0.25, 0, 0.1),
		}, box)
	end,
}

return Props

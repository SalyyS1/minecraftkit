--!strict
-- @part world/pieces/city | blocks of houses with shops and signs, neon, cars and the things that stand on a sidewalk | needs world/pen, world/pieces/shared
--
-- A street of these: w:put("city-block", { x, z, face = { 0, 0 }, floors = 6, text = "RAMEN BAR" }) side by side, 0.5 studs apart.
-- Windows are strips: a dark band with some lit panes. That reads as fifty windows and costs ten parts.
-- One channel of every neon colour stays below 200, or the glow turns it white.

local Shared = require("./shared")
local Solid = require("../base/solid") :: any
local Fronts = (require("./fronts") :: any).fronts
local Lamps = require("./lamps")
local Props = require("./props")

local PASS = { pass = true }
local City: { [string]: any } = {}

-- ----------------------------------------------------------------------------------------------- signs

-- Letters on a dark board with a glowing edge. The middle hangs at the pen.
local function neonSign(pen: any, w: number, h: number, words: string, look: string, o: any): any
	local board = pen:bar(w, h, 0.5, 0, 0, 0, "board", { name = "Board" })
	local t = math.min(0.32, h * 0.12)
	pen:bar(w + t, t, 0.7, 0, h / 2, 0, look, { pass = true, name = "Neon" })
	pen:bar(w + t, t, 0.7, 0, -h / 2, 0, look, { pass = true, name = "Neon" })
	pen:bar(t, h, 0.7, -w / 2, 0, 0, look, { pass = true, name = "Neon" })
	pen:bar(t, h, 0.7, w / 2, 0, 0, look, { pass = true, name = "Neon" })
	local color = if look == "glow" then "FF9CCB" elseif look == "glow2" then "A8F1FF" else "FFE9B8"
	pen:text(board, "Back", words, { glow = 2.2, color = o.color or color, font = o.font, wide = 0.88, high = 0.7 })
	if o.both then
		pen:text(board, "Front", words, { glow = 2.2, color = o.color or color, font = o.font, wide = 0.88, high = 0.7 })
	end
	pen:shine(w * 0.7, 17, look)
	if o.light ~= false then
		pen:light(board, "Surface", { color = pen:look(look).Color, brightness = o.light or 2, range = o.range or 16, angle = 120, face = "Back" })
	end
	return board
end

City["neon-sign"] = {
	say = "A sign with glowing letters and a glowing edge; hang it with y, the wall is behind it.", size = { 12, 4, 1 }, folder = "Lights", pass = true,
	options = { text = "the words", w = "width (12)", h = "height (3.6)", look = "glow or glow2 (glow)", light = "brightness of its light, false = none", both = "true: letters on both sides", color = "colour of the letters", font = "another font" },
	make = function(pen: any, o: any, w: any)
		neonSign(pen, o.w or 12, o.h or 3.6, o.text or w.style.names[1] or "OPEN", o.look or "glow", o)
	end,
}

-- One letter under the other, for the corner of a house. The top hangs at the pen.
local function tallSign(pen: any, words: string, size: number, look: string, o: any)
	local letters = {}
	for letter in string.gmatch(words, "%S") do
		table.insert(letters, letter)
	end
	local high = #letters * size + 0.8
	pen:bar(0.7, high, size + 0.5, 0, -high / 2, 0, "board", { name = "Board" })
	for _, z in { -1, 1 } do
		pen:bar(0.9, high + 0.3, 0.26, 0, -high / 2, z * (size / 2 + 0.3), look, { pass = true, name = "Neon" })
	end
	local color = if look == "glow" then "FF9CCB" elseif look == "glow2" then "A8F1FF" else "FFE9B8"
	for i, letter in letters do
		local plate = pen:bar(0.74, size * 0.94, size * 0.94, 0, -0.4 - (i - 0.5) * size, 0, "board", { name = "Letter" })
		for _, face in { "Right", "Left" } do
			pen:text(plate, face, letter, { glow = 2.4, color = o.color or color, wide = 1, high = 1, pixels = 24 })
		end
	end
	return high
end

City["tall-sign"] = {
	say = "A sign that sticks out of a wall with one letter below the other; give y for its top.", size = { 1, 24, 4 }, folder = "Lights", air = true, pass = true,
	options = { text = "the words", s = "size of a letter (3)", look = "glow or glow2 (glow2)", color = "colour of the letters" },
	make = function(pen: any, o: any, w: any)
		tallSign(pen, o.text or w.style.names[1] or "HOTEL", o.s or 3, o.look or "glow2", o)
	end,
}

-- ----------------------------------------------------------------------------------------------- houses of a city

-- The ground floor: a shop with a room behind it, and beside it the door of the house with a lamp.
local function shopFront(pen: any, W: number, o: any, w: any, look: string)
	local random = pen.random
	local side = if o.entry == "left" or (o.entry == nil and random:chance(0.5)) then -1 else 1
	local entry = if W < 20 then 0 else 7.4
	local loud = o.loud or (o.loud == nil and random:chance(0.2))
	Fronts.shop(pen:at(-side * entry / 2, 0, 0), W - entry, {
		kind = o.kind, text = o.text or w.style.names[random:whole(1, #w.style.names)], sign = if loud then "neon" else "painted", neon = neonSign, look = look,
		awning = if o.awning ~= nil then o.awning else random:chance(0.5), cloth = o.cloth, light = o.light,
	})
	if entry > 0 then
		local p = pen:at(side * (W - entry) / 2, 0, 0)
		p:box(entry - 0.04, 12.38, 7.9, 0, 0, -4.2, "wall2-")
		Shared.door(p:at(0, 0.5, 0), 4.6, 8, { open = 0, trim = "trim" })
		p:box(entry - 1, 0.62, 2, 0, 0, 0.8, "base", { name = "Step" })
		p:box(2.6, 0.3, 0.9, 0, 9.9, 0.4, "dark", PASS)
		p:box(2.2, 0.16, 0.6, 0, 9.76, 0.4, "flame", { name = "Light", pass = true })
	end
end

City["city-block"] = {
	say = "A house of a city street with a shop below, floors of windows, balconies, pipes and signs.", size = { 30, 70, 26 }, folder = "Buildings", flat = 4,
	options = {
		w = "width (28)", d = "depth (24)", floors = "floors above the shop (4)", text = "name of the shop", tall = "words of the tall sign at the corner", look = "neon colour: glow or glow2",
		wall = "look of the wall (wall or wall2)", roof = "tank, antenna, garden, sign or none (any)", shop = "false: a plain ground floor", loud = "true: a neon sign over the shop, false: a painted board (every third)", kind = "what the shop sells: books, plants, games, sweets, laundry, radios or noodles (any)", awning = "true or false", entry = "left or right: the door of the house beside the shop", cloth = "look of the awning (cloth)", back = "true: windows on the back too", sides = "false: no windows at the sides, when neighbours stand close", corner = "left or right: the tall sign (right)",
	},
	make = function(pen: any, o: any, w: any)
		local random = pen.random
		local W, D, floors = o.w or 28, o.d or 24, o.floors or 4
		local look = o.look or (if random:chance(0.5) then "glow" else "glow2")
		local other = if look == "glow" then "glow2" else "glow"
		pen = pen:dressed({ wall = o.wall or (if random:chance(0.5) then "wall" else "wall2") })
		local ground, story = 12.4, 10.6
		local H = ground + floors * story + random:number(0, 1.6) -- neighbours of the same floors never end at one height
		local front = pen:at(0, 0, D / 2)
		if o.shop == false then
			pen:box(W, ground, D, 0, 0, 0, "wall2")
			for _, x in { -1, 1 } do -- a plain ground floor: grids over dark windows, a ledge, a lamp
				front:box(6, 4.4, 0.5, x * (W / 2 - 5), 4, 0, "dark", { name = "Pane" })
				for k = -2, 2 do
					front:box(0.25, 4.6, 0.25, x * (W / 2 - 5) + k * 1.2, 3.9, 0.35, "metal", { pass = true })
				end
			end
			front:box(W, 0.9, 1, 0, ground - 0.6, 0.2, "trim")
			pen:box(W + 0.06, 1.4, D + 0.8, 0, 0.03, 0, "base")
			Shared.door(front:at(0, 0, 0.3), 6, 9, { open = 0, trim = "trim", lamp = true })
		else
			pen:box(W, ground, D - 8.6, 0, 0, -4.3, "wall2")
			for _, x in { -1, 1 } do
				pen:box(0.3, ground - 0.02, 8.7, x * (W / 2 - 0.12), 0, D / 2 - 4.4, "wall2")
			end
			shopFront(front, W, o, w, look)
		end
		pen:box(W, H - ground, D, 0, ground, 0, "wall", { name = "Body" })
		-- floors: a dark band of glass, lit panes, a ledge
		local sides: { any } = { front }
		if o.sides ~= false then -- sides = false saves a third of the parts when the next house stands close
			table.insert(sides, (pen:at(-W / 2, 0, 0, -90)))
			table.insert(sides, (pen:at(W / 2, 0, 0, 90)))
		end
		if o.back then
			table.insert(sides, (pen:at(0, 0, -D / 2, 180)))
		end
		if not o.back then -- the back street: a few lit rooms, a steel door, a pipe
			local rear = pen:at(0, 0, -D / 2, 180)
			for f = 0, floors - 1 do
				for i = -1, 1 do
					if random:chance(0.5) then
						local y = ground + f * story + 3
						rear:box(4.4, 5, 0.5, i * (W / 3.4), y, 0, "trim")
						rear:box(3.6, 4.2, 0.6, i * (W / 3.4), y + 0.4, 0.02, if random:chance(0.2) then "window~" else "dark", { name = "Pane" })
					end
				end
			end
			rear:box(5.4, 8.8, 0.8, W * 0.24, 0.02, 0.05, "door", { name = "Steel door" })
			rear:box(0.7, H - 2, 0.7, -W * 0.42, 0, 0.3, "metal", { name = "Pipe", pass = true })
			rear:box(W - 0.4, 1, 0.9, 0, ground - 0.4, 0.1, "trim")
		end
		local shift = random:number(-0.3, 0.3) -- where the street bends, two houses reach into each other: their side windows must not lie level
		for s, face in sides do
			local long = if s == 1 or s == 4 then W else D
			local panes = math.max(3, math.floor(long / 5.4))
			local step = (long - 4) / panes
			for f = 0, floors - 1 do
				local y = ground + f * story + 2.6 + (if s == 1 then 0 else shift)
				if s == 1 then -- the front: single windows in frames; where somebody is at home a curtain hangs at one side
					for i = 0, panes - 1 do
						local x = -long / 2 + 2 + (i + 0.5) * step
						local wide = step - 1.7
						if f < 2 then -- further up nobody sees a frame
							face:box(wide + 0.8, 5.9, 0.5, x, y - 0.4, 0.02, "trim")
							face:box(wide + 0.2, 0.3, 0.6, x, y + 3.2, 0.12, "trim")
						end
						local lit = random:chance(if f == 0 then 0.24 else 0.12) -- above the second floor one window in eight
						face:box(wide + 0.1, 5.1, 0.5, x, y - 0.05, 0.1, if lit then "window~" else "pane", { name = "Pane" })
						if lit then
							face:box(wide * 0.3, 4.9, 0.5, x + (if i % 2 == 0 then 1 else -1) * wide * 0.33, y + 0.05, 0.14, "window-", { name = "Curtain" })
						end
					end
					if f % 2 == 0 then
						face:box(long + 0.6, 0.8, 1.4, 0, y - 1.5, 0.2, "trim")
					end
				else
					face:box(long - 3, 5.6, 0.3, 0, y, 0.02 + shift * 0.3, "pane")
					for i = 0, panes - 1 do
						if random:chance(0.08) then
							face:box(step - 1, 4.8, 0.3, -long / 2 + 2 + (i + 0.5) * step, y + 0.4, 0.13 + shift * 0.3, "window-", { name = "Pane" })
						end
					end
				end
			end
		end
		-- balconies and boxes of cold air
		for f = 1, floors - 1 do
			if random:chance(0.45) then
				local x, y = random:number(-W / 2 + 6, W / 2 - 6), ground + f * story + 1.2
				front:box(8, 0.5, 3.4, x, y, 1.6, "trim", { name = "Balcony" })
				front:box(8, 0.25, 0.25, x, y + 3.2, 3.2, "dark", { name = "Rail" })
				for i = 0, 4 do
					front:box(0.2, 3, 0.2, x - 3.9 + i * 1.95, y + 0.3, 3.2, "dark", { pass = true, name = "Rail" })
				end
				if random:chance(0.5) then
					front:bar(1.4, 1.2, 1.2, x - 2.4, y + 1.1, 2.2, "leaf~", { ry = 30, rx = 12, pass = true, name = "Leaves" })
				end
			elseif random:chance(0.5) then
				local x, y = random:number(-W / 2 + 5, W / 2 - 5), ground + f * story - 0.2
				front:box(3.2, 2.06, 1.6, x, y, 1, "metal", { name = "Air box" })
				front:pole(0.2, 1.7, x - 0.5, y + 1, 1.8, "dark", { rx = 90, pass = true, name = "Fan" })
			end
		end
		front:box(0.5, H - ground, 0.5, -W / 2 + 1, ground, 0.4, "metal", { name = "Pipe", pass = true })
		-- the edge of the roof
		pen:box(W + 0.02, 1.6, D + 1.2, 0, H, 0, "trim")
		pen:box(W - 1, 1, D - 1, 0, H + 1, 0, "roof")
		if random:chance(0.12) then
			front:box(W + 0.1, 0.4, 0.5, 0, H + 0.9, 0.74, other, { name = "Neon", pass = true })
		end
		if o.tall then
			local side = if o.corner == "left" then -1 else 1
			local arm = front:at(side * (W / 2 - 1.6), H - 2.5, 2.6)
			local high = tallSign(arm, o.tall, 3.2, other, {})
			for _, y in { -1, -high + 1 } do
				arm:bar(0.35, 0.35, 2.6, 0, y, -1.6, "dark", { pass = true })
			end
			local glow = arm:bar(0.2, 0.2, 0.2, 0, -high / 2, 1, other, { Transparency = 1, pass = true })
			pen:light(glow, "Point", { brightness = 1.6, range = 22 })
		end
		-- what stands on the roof
		local kind = o.roof or ({ "tank", "antenna", "garden", "sign", "boxes" })[random:whole(1, 5)]
		local top = pen:at(0, H + 2, 0)
		if kind == "tank" then
			local t = top:at(W * 0.2, 0, -D * 0.12)
			for i = 0, 3 do
				t:at(0, 0, 0, i * 90 + 45):box(0.5, 4.6, 0.5, 0, 0, 3, "dark")
			end
			t:pole(6.4, 7.4, 0, 4.4, 0, "plank", { name = "Tank" })
			t:pole(0.4, 7.6, 0, 6, 0, "dark")
			t:pole(0.4, 7.6, 0, 9, 0, "dark")
			t:pyramid(6.8, 2.6, 6.8, 0, 10.8, 0, "dark")
			t:pyramid(6.8, 2.6, 6.8, 0, 10.8, 0, "dark+", { ry = 45 })
		elseif kind == "antenna" then
			local t = top:at(-W * 0.2, 0, 0)
			t:box(5, 3, 5, 0, 0, 0, "metal")
			t:pole(13, 0.4, 0, 3, 0, "dark")
			for i = 1, 3 do
				t:bar(4.4 - i, 0.2, 0.2, 0, 6 + i * 2.6, 0, "dark", { pass = true })
			end
			t:ball(0.8, 0, 16.4, 0, "danger", { pass = true, name = "Lamp" })
		elseif kind == "garden" then
			for i = -1, 1 do
				top:box(5, 1.4, 3, i * 7, 0, D * 0.25, "wood")
				for k = 1, 3 do
					top:bar(2.2, 1.9, 2.2, i * 7 - 3 + k * 1.5, 2, D * 0.25, "leaf~", { ry = k * 30, rx = 14, pass = true, name = "Leaves" })
				end
			end
			Lamps["string-lights"].make(pen, { from = { -W / 2 + 2, H + 8, -4 }, to = { W / 2 - 2, H + 8, D / 2 - 2 }, look = "window", off = true })
			for _, x in { -W / 2 + 2, W / 2 - 2 } do
				pen:box(0.4, 7, 0.4, x, H + 1.4, if x < 0 then -4 else D / 2 - 2, "dark")
			end
		elseif kind == "sign" then
			for _, x in { -5, 5 } do
				top:box(0.5, 6, 0.5, x, 0, D / 2 - 3, "dark")
				top:beam({ x, 5, D / 2 - 3 }, { x, 0, D / 2 - 7 }, 0.4, 0.4, "dark", { pass = true })
			end
			neonSign(top:at(0, 6.6, D / 2 - 2.6), 15, 4.6, w.style.names[random:whole(1, #w.style.names)], other, { light = 1.6, range = 18 })
		else
			top:box(7, 4, 5, -W * 0.2, 0, -2, "metal")
			top:box(4, 6, 4, W * 0.22, 0, 1, "wall2")
			top:box(2.4, 2.4, 2.4, W * 0.02, 0, 3, "metal")
		end
	end,
}

City["sign-tower"] = {
	say = "A slim tower with a giant tall sign, rings of light and a screen: the landmark of a city at night.", size = { 34, 150, 34 }, folder = "Buildings", flat = 6,
	options = { text = "the words of the sign (MOTHLIGHT)", high = "height (118)", screen = "words on the screen" },
	make = function(pen: any, o: any)
		local high = o.high or 118
		pen:box(34, 3, 34, 0, 0, 0, "base")
		pen:box(28, 14, 28, 0, 0, 0, "wall")
		pen:box(29, 1, 29, 0, 14, 0, "trim")
		for i = 0, 3 do
			local f = pen:at(0, 3, 14, 0):at(0, 0, 0)
			f = pen:at(0, 0, 0, i * 90):at(0, 3, 14)
			f:box(20, 8, 0.4, 0, 0.6, 0.05, "window", { name = "Pane", Transparency = 0.1 })
			for k = 0, 4 do
				f:box(0.6, 9, 0.8, -10 + k * 5, 0, 0.2, "trim")
			end
		end
		-- the shaft: two crossed boxes, bands of windows
		local S = 17
		pen:box(S, high - 14, S, 0, 14, 0, "wall")
		pen:box(S + 2.4, high - 22, S * 0.5, 0, 14, 0, "wall-")
		pen:box(S * 0.5, high - 22, S + 2.4, 0, 14, 0, "wall-")
		local random = pen.random
		for i = 0, 3 do
			local f = pen:at(0, 0, 0, i * 90):at(0, 0, S / 2 + 1.2)
			for y = 22, high - 16, 9 do
				if random:chance(0.8) then
					f:box(6.6, 4.6, 0.3, 0, y, 0.02, if random:chance(0.7) then "window~" else "dark", { name = "Pane", pass = true, Transparency = random:number(0, 0.3) })
				end
			end
			f:box(0.5, high - 24, 0.5, S * 0.25 + 0.2, 15, 0, if i % 2 == 0 then "glow" else "glow2", { name = "Neon", pass = true })
		end
		-- the sign looks to both sides of the street
		local sign = pen:at(0, high - 6, S / 2 + 4.2)
		local n = tallSign(sign, o.text or "MOTHLIGHT", 7.4, "glow", {})
		for _, y in { -2, -n / 2, -n + 2 } do
			sign:bar(1, 1, 4.4, 0, y, -3.4, "dark", { pass = true })
		end
		local shine = sign:bar(0.2, 0.2, 0.2, 0, -n * 0.75, 3, "glow", { Transparency = 1, pass = true })
		pen:light(shine, "Point", { brightness = 3, range = 50 })
		-- the head: rings and a needle
		pen:pole(3, 30, 0, high - 8, 0, "trim")
		pen:pole(0.7, 31, 0, high - 7.2, 0, "glow2", { name = "Neon", pass = true })
		pen:pole(7, 23, 0, high - 5, 0, "glass", { Transparency = 0.25, name = "Glass" })
		pen:pole(6.6, 20, 0, high - 5, 0, "window", { name = "Glow", Transparency = 0.3, pass = true })
		pen:pole(2, 27, 0, high + 2, 0, "trim")
		pen:pole(0.6, 28, 0, high + 2.4, 0, "glow", { name = "Neon", pass = true })
		pen:pole(5, 12, 0, high + 4, 0, "wall")
		pen:pole(24, 1.1, 0, high + 9, 0, "metal")
		pen:ball(2, 0, high + 33, 0, "danger", { pass = true, name = "Lamp" })
		local screen = pen:at(0, 25, S / 2 + 1.5)
		local board = screen:box(15, 9, 0.6, 0, 0, 0.3, "accent2", { name = "Screen" })
		screen:box(16, 10, 0.5, 0, -0.5, 0, "dark")
		pen:text(board, "Back", o.screen or "TONIGHT: ROOFTOP RUN", { glow = 1.6, color = "0E1430", pixels = 20 })
		pen:light(board, "Surface", { brightness = 1.6, range = 34, angle = 110, face = "Back", color = "7FE6FF" })
	end,
}

City["street-gate"] = {
	say = "A gate over a street: two posts, a board with a frame of small bulbs and letters of light. Give w for the street.", size = { 30, 24, 3 }, folder = "Buildings", lazy = 0,
	options = { text = "the words (NIGHT MARKET)", w = "studs between the posts (27)", look = "neon colour: glow or glow2 (glow)", high = "height of the lower edge of the board (13)", light = "false: no lamp" },
	make = function(pen: any, o: any)
		local w, high, look = o.w or 27, o.high or 13, o.look or "glow"
		local H = 6.4
		for _, s in { -1, 1 } do
			local x = s * (w / 2 + 1)
			pen:box(3, 1.6, 3, x, 0, 0, "base")
			pen:box(1.9, high + H + 1.6, 1.9, x, 0, 0, "trim")
			pen:box(2.5, 0.8, 2.5, x, high + H + 1.6, 0, "wall2")
			pen:box(0.3, high - 3.2, 0.3, x, 2, 1.05, look, { pass = true, name = "Neon" })
			pen:beam({ s * (w / 2 + 0.2), high - 3.4, 0 }, { s * (w / 2 - 4), high, 0 }, 0.7, 0.8, "trim", PASS)
		end
		pen:box(w + 2, 0.9, 2.1, 0, high - 0.6, 0, "trim")
		pen:box(w + 4.6, 1, 2.6, 0, high + H, 0, "wall2")
		local board = pen:box(w, H - 0.2, 0.9, 0, high + 0.1, 0, "board", { name = "Board" })
		for _, side in { -1, 1 } do
			pen:box(w - 1.2, 0.26, 0.26, 0, high + 0.9, side * 0.5, look, { pass = true, name = "Neon" })
			pen:box(w - 1.2, 0.26, 0.26, 0, high + H - 1, side * 0.5, look, { pass = true, name = "Neon" })
			pen:text(board, if side > 0 then "Back" else "Front", o.text or "NIGHT MARKET", { glow = 2.4, color = if look == "glow2" then "A8F1FF" else "FFB0D0", wide = 0.86, high = 0.66 })
		end
		local n = math.floor(w / 1.9)
		for i = 0, n do -- small bulbs under and over the board
			local x = -w / 2 + i * w / n
			pen:dot(0.5, x, high - 0.4, 1.15, "flame", { pass = true, name = "Bulb" })
			pen:dot(0.5, x, high + H + 0.5, 1.4, "flame", { pass = true, name = "Bulb" })
		end
		pen:at(0, 6, 0):shine(w * 0.7, 40, look, { both = true, clear = 0.91 })
		if o.light ~= false then
			pen:light(board, "Surface", { color = pen:look(look).Color, brightness = 2.4, range = 34, angle = 130, face = "Back" })
			pen:light(board, "Surface", { color = pen:look(look).Color, brightness = 1.8, range = 26, angle = 130, face = "Front" })
		end
	end,
}

City["bowl-sign"] = {
	say = "A giant bowl of noodles with an egg and chopsticks, lit from below: the sign of a noodle bar. Give y for the roof or arm it stands on.", size = { 11, 11, 9 }, folder = "Lights", pass = true, options = { look = "look of the bowl (accent)", light = "false: no lamp" },
	make = function(given: any, o: any)
		local look = o.look or "accent"
		given:box(3, 1, 3, 0, 0, 0, "dark", { name = "Foot" })
		local pen = given:at(0, 0.8, 0.4, 0, 32) -- it leans to the street, so that one looks into it from below
		pen:pole(0.8, 3.4, 0, 0, 0, look .. "-", { name = "Bowl" })
		Solid.lathe(pen, { { 2, 0.7 }, { 3.7, 2.3 }, { 4.5, 4.6 } }, 10, look, 0.4)
		pen:pole(0.5, 9.3, 0, 4.4, 0, "cloth2", { name = "Bowl" })
		pen:pole(0.34, 8.4, 0, 4.72, 0, "#C9803C", { name = "Soup" })
		for i = 0, 6 do -- noodles in loops
			local a = i * 0.9
			pen:egg(3.3, 0.9, 1, math.cos(a) * 1.7, 5.15 + (i % 3) * 0.16, math.sin(a) * 1.7, "#F0CD84", { ry = i * 50, pass = true, name = "Noodle" })
		end
		pen:egg(2.3, 1.3, 1.9, -1.6, 5.5, 1.6, "white", { pass = true, name = "Egg", rz = 14 })
		pen:egg(1.1, 0.7, 1, -1.5, 6, 1.8, "gold", { pass = true, name = "Egg" })
		pen:bar(2.4, 2.9, 0.25, 2.4, 6.2, -1.4, "#4C6B4E", { rx = -12, rz = -10, pass = true, name = "Leaf" })
		for i = 0, 1 do
			pen:tube({ -1 + i * 0.9, 5, -1 }, { 5.2 + i * 0.7, 10.4 - i * 0.5, -2.6 }, 0.42, "gold", { pass = true, name = "Chopstick" })
		end
		if o.light ~= false then
			local lamp = pen:box(1.4, 0.4, 0.6, 0, 0.6, 5.2, "dark", PASS)
			pen:light(lamp, "Point", { color = "FFC07A", brightness = 2.4, range = 14 })
		end
	end,
}

City.scooter = {
	say = "A small scooter on its stand, with a box on the back.", size = { 2.4, 4.6, 6.6 }, folder = "Props", lazy = 14, options = { look = "colour (accent2)", box = "false: no box on the back" },
	make = function(pen: any, o: any)
		local look = o.look or "accent2"
		local p = pen:at(0, 0, 0, 0, 0, -7)
		for _, z in { -2, 2.2 } do
			p:roll(0.62, 1.9, 0, 0.95, z, "dark", { name = "Wheel" })
			p:roll(0.7, 1, 0, 0.95, z, "metal", { pass = true, name = "Wheel" })
		end
		p:bar(1.1, 0.5, 2.2, 0, 1.1, 0.4, look)
		p:bar(1.5, 1.7, 2.6, 0, 2, -1.7, look, { rx = -6 })
		p:bar(1.6, 2.5, 0.5, 0, 2.2, 1.5, look, { rx = 20 })
		p:bar(1.2, 0.4, 2.5, 0, 3, -1.5, "dark", { name = "Seat" })
		p:bar(0.9, 0.35, 1.7, 0, 2, 2.3, look, { rx = -8, name = "Fender" })
		p:tube({ 0, 1.2, 2.2 }, { 0, 4.1, 1.2 }, 0.3, "metal", PASS)
		p:roll(2.4, 0.26, 0, 4.1, 1.2, "dark", { pass = true, name = "Handle" })
		p:bar(0.8, 0.6, 0.5, 0, 3.6, 1.62, look .. "+")
		p:bar(0.5, 0.36, 0.2, 0, 3.6, 1.9, "flame", { pass = true, name = "Lamp" })
		p:bar(0.6, 0.24, 0.2, 0, 2.6, -3.04, "danger", { pass = true, name = "Lamp" })
		if o.box ~= false then
			p:box(1.8, 1.7, 1.7, 0, 3.1, -3, "cloth2")
			p:box(1.96, 0.3, 1.86, 0, 4.72, -3, "accent")
		end
		pen:beam({ 0.3, 1.2, 0 }, { 0.9, 0, -0.2 }, 0.16, 0.16, "metal", PASS)
	end,
}

City["cable-pole"] = {
	say = "A street pole with cross arms, a grey box and a lamp; hang cables on it at 22 studs.", size = { 6, 28, 6 }, folder = "Lights", stem = 1, lazy = 6, options = { light = "false: the lamp is off", arm = "how far the lamp reaches out (5)" },
	make = function(pen: any, o: any)
		pen:pole(28, 1.1, 0, 0, 0, "metal-")
		pen:pole(2.4, 1.7, 0, 0, 0, "base")
		for i, y in { 21.4, 24.6 } do
			pen:box(6 - i * 0.8, 0.4, 0.4, 0, y, 0.6, "dark", PASS)
			for _, x in { -2.2, -0.9, 0.9, 2.2 } do
				pen:pole(0.7, 0.36, x, y + 0.4, 0.6, "metal", PASS)
			end
		end
		pen:pole(3.4, 1.9, 1.1, 16.4, -0.6, "metal", { name = "Box" })
		local reach = o.arm or 5
		pen:beam({ 0, 13, 0 }, { 0, 14, reach }, 0.35, 0.35, "metal-", PASS)
		pen:box(1.5, 0.4, 2.2, 0, 13.7, reach, "dark", PASS)
		local lamp = pen:box(1.1, 0.16, 1.7, 0, 13.56, reach, "flame", { name = "Light", pass = true })
		if o.light ~= false then
			pen:light(lamp, "Spot", { color = "FFC98A", brightness = 2.2, range = 26, angle = 110 })
		end
		pen:box(1.5, 2.2, 0.1, 0, 4.4, 0.6, "cloth2", { pass = true, name = "Poster", rz = 2 })
	end,
}

City.billboard = {
	say = "A large board on two legs with words, lit from below.", size = { 24, 26, 6 }, folder = "Props", lazy = 6, options = { text = "the words", w = "width (22)", h = "height (10)", high = "underside (13)", look = "colour of the board (accent)" },
	make = function(pen: any, o: any, w: any)
		local wide, tall, high = o.w or 22, o.h or 10, o.high or 13
		for _, x in { -wide * 0.3, wide * 0.3 } do
			pen:box(1.1, high + tall - 1, 1.1, x, 0, -1, "dark")
			pen:beam({ x, high * 0.8, -1 }, { x, 0, -5 }, 0.7, 0.7, "dark")
		end
		local board = pen:box(wide, tall, 0.8, 0, high, 0, o.look or "accent", { name = "Board" })
		pen:box(wide + 1, 0.8, 1.2, 0, high - 0.5, 0, "dark")
		pen:box(wide + 1, 0.8, 1.2, 0, high + tall - 0.3, 0, "dark")
		pen:text(board, "Back", o.text or w.style.names[2] or "SOON", { pixels = 20, glow = 1 })
		pen:box(wide - 2, 0.4, 2, 0, high - 1, 2, "dark")
		for _, x in { -wide * 0.3, wide * 0.3 } do
			pen:box(0.5, 0.36, 3, x, high - 0.98, 0.2, "dark")
		end
		for _, x in { -wide * 0.32, 0, wide * 0.32 } do
			local lamp = pen:box(1.6, 0.6, 0.8, x, high - 0.5, 2.6, "window", { name = "Lamp", pass = true, rx = 30 })
			if x == 0 then
				pen:light(lamp, "Spot", { brightness = 3, range = 20, angle = 120, face = "Top" })
			end
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- on the street

City.car = {
	say = "A small car with lights; parked, not driving.", size = { 7, 6, 15 }, folder = "Props", lazy = 2, options = { look = "colour (shirt~)", kind = "car, taxi or van (car)", lights = "true: head lamps on" },
	make = function(pen: any, o: any)
		local paint = if o.kind == "taxi" then "gold" else o.look or "shirt"
		local van = o.kind == "van"
		pen = pen:dressed({ paint = paint .. ":SmoothPlastic" })
		pen:box(6.4, 1.8, 14.4, 0, 1.2, 0, "paint", { Reflectance = 0.08 })
		pen:box(6.6, 0.5, 14.8, 0, 1.2, 0, "dark")
		if van then
			pen:box(6.2, 4.4, 11, 0, 3, -1.6, "paint")
			pen:wedge(6.2, 2.2, 2.4, 0, 3, 5.1, "paint", { ry = 180 })
			pen:bar(5.6, 2.6, 0.2, 0, 5.6, 4.1, "dark", { rx = -14, Reflectance = 0.2, name = "Pane" })
		else
			pen:box(5.6, 1.9, 5.4, 0, 3, -0.8, "dark", { name = "Pane", Reflectance = 0.2 })
			pen:box(5.5, 0.4, 4.8, 0, 4.8, -0.8, "paint")
			pen:wedge(5.6, 1.9, 2.4, 0, 3, 3.1, "dark", { ry = 180, name = "Pane", Reflectance = 0.2 })
			pen:wedge(5.6, 1.9, 1.8, 0, 3, -4.4, "dark", { name = "Pane", Reflectance = 0.2 })
			for _, x in { -2.7, 2.7 } do
				pen:box(0.25, 1.9, 0.4, x, 3, -0.6, "paint", { pass = true })
			end
		end
		for _, x in { -1, 1 } do
			for _, z in { -4.4, 4.4 } do
				pen:roll(1.1, 2.7, x * 2.9, 1.35, z, "dark", { name = "Wheel" })
				pen:roll(1.16, 1.4, x * 2.9, 1.35, z, "metal", { name = "Wheel", pass = true })
			end
			local head = pen:box(1.3, 0.7, 0.3, x * 2.2, 2, 7.15, if o.lights == false then "white" else "window", { pass = true, name = "Lamp" })
			pen:box(1.3, 0.6, 0.3, x * 2.2, 2.1, -7.15, if o.lights == false then "accent" else "danger", { pass = true, name = "Lamp" })
			if o.lights and x == 1 then
				pen:light(head, "Spot", { brightness = 2.4, range = 30, angle = 60, face = "Back" })
			end
			pen:box(0.4, 0.6, 0.7, x * 3.2, 2.9, 2.4, "paint", { pass = true, name = "Mirror" })
		end
		if o.kind == "taxi" then
			local sign = pen:box(2.4, 0.9, 0.8, 0, 5.2, -0.8, "window", { pass = true, name = "Sign" })
			pen:text(sign, "Back", "TAXI", { color = "2A2230", pixels = 30, glow = 1 })
		end
	end,
}

City.vending = {
	say = "A vending machine that lights the wall.", size = { 4.4, 8, 3 }, folder = "Props", options = { look = "colour (accent2)", text = "the words (COLD)", light = "false: no light" },
	make = function(pen: any, o: any)
		local look = o.look or "accent2"
		pen:box(4.4, 7.8, 2.8, 0, 0, 0, look)
		local pane = pen:box(3.4, 4, 0.2, 0, 2.7, 1.36, "window", { name = "Pane", Transparency = 0.1 })
		for r = 0, 2 do
			for c = 0, 3 do
				pen:pole(0.95, 0.6, -1.2 + c * 0.8, 2.85 + r * 1.25, 1.55, ({ "accent", "accent2", "gold", "go", "white" })[(r * 4 + c) % 5 + 1], { pass = true, name = "Can" })
			end
		end
		pen:box(3.4, 0.9, 0.3, 0, 0.8, 1.4, "dark")
		pen:shine(3, 8, "window+")
		local head = pen:box(3.8, 0.9, 0.2, 0, 7.1 - 0.3, 1.36, "white", { name = "Head" })
		pen:text(head, "Back", o.text or "COLD", { color = "20304A", pixels = 30 })
		if o.light ~= false then
			pen:light(pane, "Surface", { brightness = 1.6, range = 12, angle = 110, face = "Back" })
		end
	end,
}

City.hydrant = {
	say = "A fire hydrant.", size = { 2, 3.4, 2 }, folder = "Props", stem = 0.8, options = {},
	make = function(pen: any)
		pen:pole(0.4, 1.9, 0, 0, 0, "accent-")
		pen:pole(2, 1.2, 0, 0.3, 0, "accent")
		pen:pole(0.35, 1.6, 0, 2.1, 0, "accent-")
		pen:ball(1.2, 0, 2.6, 0, "accent")
		pen:roll(2, 0.6, 0, 1.7, 0, "accent-")
		pen:roll(0.5, 0.6, 0, 1.5, 0.7, "gold", { ry = 90 })
	end,
}

City.trash = {
	say = "A trash can with bags beside it.", size = { 5, 4, 3 }, folder = "Props", lazy = 40, stem = 1.6, options = { bags = "how many bags (2)" },
	make = function(pen: any, o: any)
		local random = pen.random
		pen:pole(3, 2.2, -0.8, 0, 0, "metal")
		pen:pole(0.3, 2.5, -0.8, 1.1, 0, "metal-")
		pen:pole(0.4, 2.6, -0.8, 3, 0, "metal+", { rz = random:number(-9, 3) })
		for i = 1, o.bags or 2 do
			local x, z = 0.6 + i * 0.9, random:number(-0.6, 1)
			pen:egg(1.9, 1.6, 1.8, x, 0.7, z, "dark~", { pass = true, name = "Bag" })
			pen:bar(0.4, 0.6, 0.4, x, 1.6, z, "dark", { rz = 20, pass = true, name = "Bag" })
		end
	end,
}

City.dumpster = {
	say = "A large steel container for the back street.", size = { 9, 6, 5 }, folder = "Props", lazy = 6, options = {},
	make = function(pen: any)
		pen:box(8.6, 4, 4.4, 0, 0.6, 0, "shutter")
		for i = -1, 1 do
			pen:box(0.5, 4.1, 4.8, i * 3.6, 0.6, 0, "shutter-")
		end
		pen:bar(8.8, 0.35, 2.4, 0, 4.9, 1.1, "dark", { rx = 8 })
		pen:bar(8.8, 0.35, 2.4, 0, 5.3, -1.35, "dark", { rx = -40 })
		for _, x in { -3.6, 3.6 } do
			pen:box(0.8, 0.7, 4, x, 0, 0, "dark")
		end
		pen:egg(2.6, 1.6, 2.2, -1, 4.8, 0.2, "dark+", { pass = true, name = "Bag" })
	end,
}

City["traffic-light"] = {
	say = "A traffic light on a pole.", size = { 5, 14, 2 }, folder = "Lights", stem = 0.6, options = { on = "red, yellow or green (green)", arm = "length of an arm over the road (0)" },
	make = function(pen: any, o: any)
		local arm = o.arm or 0
		pen:pole(1, 1.3, 0, 0, 0, "dark")
		pen:pole(12.6, 0.55, 0, 0.6, 0, "dark")
		if arm > 0 then
			pen:roll(arm, 0.4, arm / 2, 12.6, 0, "dark")
		end
		local h = pen:at(arm, if arm > 0 then 10.6 else 9.4, 0.7)
		h:box(1.9, 4.8, 1.2, 0, 0, 0, "dark")
		for i, name in { "green", "yellow", "red" } do
			local on = (o.on or "green") == name
			local look = ({ green = "go", yellow = "gold", red = "danger" })[name]
			local lamp = h:pole(0.2, 1.1, 0, -0.1 + i * 1.45 - 0.8, 0.62, if on then look else "dark+", { rx = 90, pass = true, name = "Lamp" })
			if on then
				pen:light(lamp, "Point", { brightness = 1, range = 9 })
			end
			h:bar(1.4, 0.2, 0.8, 0, 0.45 + i * 1.45 - 0.7, 0.9, "dark", { pass = true })
		end
	end,
}

City["bus-stop"] = {
	say = "A bus stop with a glass roof, a bench and a lit poster.", size = { 16, 11, 6 }, folder = "Buildings", options = { text = "words on the poster" },
	make = function(pen: any, o: any, w: any)
		for _, x in { -7.4, 0, 7.4 } do
			pen:box(0.5, 9.4, 0.5, x, 0, -2.2, "dark")
		end
		pen:box(15.6, 0.4, 5.4, 0, 9.4, 0, "glass", { name = "Glass", Transparency = 0.3 })
		pen:box(16, 0.6, 0.4, 0, 9.3, 2.7, "dark")
		pen:box(16, 0.6, 0.4, 0, 9.3, -2.6, "dark")
		pen:box(14.4, 7, 0.2, 0, 1.6, -2.3, "glass", { name = "Glass" })
		Props.bench.make(pen:at(-2.2, 0, -0.6), { plain = true })
		local case = pen:box(0.7, 8, 4.6, 7.4, 0.6, 0.2, "dark", { name = "Case" })
		local poster = pen:box(0.9, 7, 3.8, 7.4, 1.1, 0.2, "window", { name = "Poster" })
		pen:text(poster, "Left", o.text or w.style.names[3] or "LAST BUS 1:10", { color = "2A2140", pixels = 24, glow = 1 })
		pen:text(poster, "Right", o.text or w.style.names[3] or "LAST BUS 1:10", { color = "2A2140", pixels = 24, glow = 1 })
		pen:light(poster, "Point", { brightness = 1.2, range = 14 })
	end,
}

City["food-stand"] = {
	say = "A small noodle stand with stools, cloth in front, steam and lanterns.", size = { 14, 12, 9 }, folder = "Buildings", lazy = 4, options = { text = "the name", look = "glow or glow2 (glow)" },
	make = function(pen: any, o: any, w: any)
		pen:box(13, 0.4, 7, 0, 0, -0.6, "plank")
		for _, x in { -6, 6 } do
			for _, z in { -3.6, 2 } do
				pen:box(0.6, 9.6, 0.6, x, 0.4, z, "wood")
			end
		end
		pen:box(12.4, 9, 0.4, 0, 0.4, -3.8, "plank-")
		pen:box(12.8, 2.8, 1.4, 0, 0.4, 1.8, "plank")
		pen:box(13.4, 0.4, 2.2, 0, 3.2, 2, "wood")
		for i = -1, 1 do
			pen:pole(0.9, 1.5, i * 3.4, 3.6, 2, "white", { pass = true, name = "Bowl" })
			pen:pole(0.12, 1.3, i * 3.4, 4.45, 2, "gold", { pass = true, name = "Soup" })
			pen:pole(1.9, 0.4, i * 3.4, 0, 4.2, "dark")
			pen:pole(0.4, 1.9, i * 3.4, 1.9, 4.2, "accent")
		end
		pen:box(14.6, 0.5, 9, 0, 10, -0.4, "roof", { rx = 4 })
		for i = 0, 5 do -- short curtains
			pen:box(1.9, 2.6, 0.12, -5 + i * 2, 7.3, 2.4, if i % 2 == 0 then "cloth" else "cloth2", { pass = true, name = "Curtain", rx = pen.random:number(-4, 4) })
		end
		neonSign(pen:at(0, 11.6, 3.9), 11, 2.6, o.text or "NOODLE 88", o.look or "glow", { light = 2, range = 16 })
		for _, x in { -6.6, 6.6 } do
			local lamp = pen:egg(1.7, 2.2, 1.7, x, 8.2, 3.6, "danger", { pass = true, name = "Lantern", Transparency = 0.1 })
			pen:light(lamp, "Point", { brightness = 1.5, range = 14, color = "FF8A5A" })
			pen:box(0.1, 0.9, 0.1, x, 9.2, 3.6, "dark", { pass = true })
		end
		local pot = pen:pole(1.7, 2.2, -3.6, 3.4, -1.6, "metal")
		pen:box(5, 3, 2, -3.6, 0.4, -1.6, "metal-")
		pen:make("Smoke", { Opacity = 0.07, RiseVelocity = 3, Size = 0.6 }, pot)
		local inside = pen:box(8, 0.2, 0.5, 0, 9.86, -1, "window", { pass = true, name = "Lamp" })
		pen:light(inside, "Point", { brightness = 1.6, range = 16 })
	end,
}

City.crosswalk = {
	say = "White bars across a road; x and z are the middle of the road, turn is the direction of the road.", size = { 26, 0.3, 9 }, folder = "Paths", pass = true, options = { w = "width of the road (26)", d = "length of the bars (9)" },
	make = function(pen: any, o: any)
		local w, d = o.w or 26, o.d or 9
		local n = math.floor(w / 4)
		for i = 0, n - 1 do
			pen:box(2.1, 0.07, d, -w / 2 + (i + 0.5) * w / n, 0.12, 0, "line", { pass = true })
		end
	end,
}

City.puddle = {
	say = "A wet spot that mirrors the lights.", size = { 9, 0.1, 6 }, folder = "Paths", vary = 0.35, free = true, pass = true, options = { s = "size (8)" },
	make = function(pen: any, o: any)
		local s, random = o.s or 8, pen.random
		for i = 1, 3 do
			pen:pole((0.01 + i * 0.011) / pen.k, s * random:number(0.45, 0.8), random:number(-s * 0.25, s * 0.25), 0.1 / pen.k, random:number(-s * 0.2, s * 0.2), "dark", { Reflectance = 0.45, Transparency = 0.25, pass = true, name = "Puddle", Material = pen:look("glass").Material })
		end
	end,
}

City.cables = {
	say = "Cables between two points, for the space between houses.", size = { 30, 4, 2 }, line = true, air = true, pass = true, folder = "Props", options = { from = "{ x, y, z }", to = "{ x, y, z }", n = "how many (3)", sag = "how deep (3)" },
	make = function(pen: any, o: any)
		local a, b = o.from or { -15, 30, 0 }, o.to or { 15, 30, 0 }
		for i = 1, o.n or 3 do
			local d = (i - 2) * 0.7
			pen:rope({ a[1], a[2] + d, a[3] + d }, { b[1], b[2] + d * 1.3, b[3] - d }, (o.sag or 3) * (0.8 + i * 0.2), 6, 0.16, "dark")
		end
	end,
}

City.arcade = {
	say = "An arcade machine with a glowing screen.", size = { 4, 8, 4 }, folder = "Props", options = { look = "glow or glow2", text = "name of the game" },
	make = function(pen: any, o: any)
		local look = o.look or (if pen.random:chance(0.5) then "glow" else "glow2")
		pen:box(3.6, 3, 3.4, 0, 0, 0, "dark")
		pen:bar(3.6, 0.5, 1.8, 0, 3.2, 1, "accent", { rx = 14 })
		pen:box(3.6, 4.6, 1.9, 0, 3, -0.75, "dark")
		local screen = pen:bar(2.9, 2.4, 0.16, 0, 4.8, 0.32, look, { rx = -14, pass = true, name = "Screen" })
		pen:box(3.7, 1.1, 2.6, 0, 6.6, -0.4, "dark")
		local head = pen:box(3.3, 0.9, 0.2, 0, 6.7, 0.95, "white", { pass = true, name = "Head" })
		pen:text(head, "Back", o.text or "STAR DUST", { color = "2A1A4A", glow = 1, pixels = 36 })
		pen:ball(0.4, -0.8, 3.7, 1.2, "danger", { pass = true })
		pen:pole(0.2, 0.35, 0.5, 3.4, 1.3, "go", { pass = true, rx = 14 })
		pen:light(screen, "Surface", { brightness = 1.6, range = 9, angle = 100, face = "Back" })
	end,
}

City.neonSign = { hidden = true, make = neonSign }
return City

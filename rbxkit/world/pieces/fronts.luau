--!strict
-- @part world/pieces/fronts | shops of a city at night: rooms with depth and something in them, behind glass or open to the street | needs world/pen
--
-- A helper for city-block, night-shop and whoever builds a street. The pen stands at the foot of the shop, in the middle of its front.
--   Fronts.shop(pen, 17, { kind = "books", text = "TAPE & VINYL", awning = true, glow = false })

local Fronts: { [string]: any } = {}

local PASS = { pass = true }
local function goods(name: string): any
	return { pass = true, name = name }
end

Fronts.kinds = { "books", "plants", "games", "sweets", "laundry", "radios" }

-- What stands in the room. The pen is the pen of the shop; w is the width inside, deep the depth; the back wall is at -deep.
local ROOM: { [string]: (any, number, number, any) -> () } = {
	books = function(pen: any, w: number, deep: number)
		local random = pen.random
		for row = 0, 3 do
			local y = 0.6 + row * 2.1
			pen:box(w - 0.6, 0.2, 1.3, 0, y, -deep + 0.9, "wood")
			local x = -w / 2 + 0.7
			while x < w / 2 - 1.6 do
				local thick, high = random:number(0.5, 1.5), random:number(1.1, 1.75)
				if random:chance(0.86) then
					pen:box(thick - 0.06, high, 0.9, x + thick / 2, y + 0.2, -deep + 0.95, random:pick({ "cloth2", "gold", "wood+", "accent-", "accent2-", "wall2+", "cloth2-", "gold-" }), goods("Books"))
				end
				x += thick
			end
		end
		pen:box(w * 0.4, 2.1, 2, -w * 0.18, 0.4, -deep + 4.2, "wood", { name = "Table" })
		for i = 0, 3 do
			pen:box(1.3, 0.3 + i % 2 * 0.3, 1.5, -w * 0.18 - 2.2 + i * 1.5, 2.5, -deep + 4.2, random:pick({ "cloth2", "gold", "accent" }), goods("Books"))
		end
	end,
	plants = function(pen: any, w: number, deep: number)
		local random = pen.random
		for step = 0, 2 do
			pen:box(w - 1, 0.35, 1.5, 0, 1 + step * 1.9, -deep + 4 - step * 1.4, "plank")
			local n = math.max(3, math.floor(w / 2.6))
			for i = 0, n - 1 do
				local p = pen:at(-w / 2 + 1.4 + i * (w - 2.8) / (n - 1), 1.35 + step * 1.9, -deep + 4 - step * 1.4)
				p:pole(0.7, 0.85, 0, 0, 0, random:pick({ "accent-", "cloth2-", "gold-", "wood+" }), goods("Pot"))
				local h = random:number(0.9, 1.9)
				p:form("clump", h * 0.95, h, h * 0.95, 0, 0.6 + h / 2, 0, "#5E8F62~", { ry = random:number(0, 360), pass = true, name = "Plant", shape = random:whole(1, 2) })
			end
		end
	end,
	games = function(pen: any, w: number, deep: number)
		local n = math.max(2, math.floor(w / 3.9))
		for i = 0, n - 1 do
			local p = pen:at(-w / 2 + (i + 0.5) * w / n, 0.4, -deep + 1.9)
			local look = if i % 3 == 1 then "glow" else "glow2"
			p:box(2.9, 7, 1.6, 0, 0, -0.5, "dark")
			p:box(2.8, 2.6, 2.6, 0, 0, 0.2, "wall-")
			p:bar(2.98, 0.4, 1.5, 0, 2.8, 0.9, "trim+", { rx = 14 })
			p:bar(2.2, 1.9, 0.14, 0, 4.6, 0.36, look, { rx = -12, pass = true, name = "Screen" })
			p:box(3, 0.9, 1.8, 0, 6.2, -0.1, if i % 2 == 0 then "accent-" else "gold-")
			p:pole(1.3, 1.3, 0, 0, 2.7, "metal", { name = "Stool" })
			p:pole(0.3, 1.6, 0, 1.3, 2.7, "accent", { name = "Stool" })
		end
	end,
	sweets = function(pen: any, w: number, deep: number)
		local random = pen.random
		for row = 0, 1 do
			local y = 3 + row * 2.4
			pen:box(w - 0.8, 0.22, 1.4, 0, y, -deep + 0.9, "wood+")
			local n = math.floor(w / 1.7)
			for i = 0, n - 1 do
				local x = -w / 2 + 1.1 + i * (w - 2.2) / (n - 1)
				pen:pole(1.2, 1, x, y + 0.22, -deep + 0.95, random:pick({ "accent", "gold", "cloth2", "accent2", "accent-", "gold-" }), goods("Jar"))
				pen:pole(0.24, 0.8, x, y + 1.42, -deep + 0.95, "wood", goods("Jar"))
			end
		end
		pen:box(w * 0.62, 2.6, 1.8, -w * 0.12, 0.4, -deep + 4.4, "cloth2", { name = "Counter" })
		pen:box(w * 0.62 + 0.3, 0.25, 2.1, -w * 0.12, 3, -deep + 4.4, "wood+", { name = "Counter" })
		for i = 0, 4 do
			local p = pen:at(-w * 0.12 + (i - 2) * w * 0.12, 3.25, -deep + 4.5)
			p:pole(0.2, 1.1, 0, 0, 0, "white", goods("Cake"))
			p:pole(0.6, 0.85, 0, 0.2, 0, if i % 2 == 0 then "accent" else "gold", goods("Cake"))
		end
	end,
	laundry = function(pen: any, w: number, deep: number)
		local n = math.max(3, math.floor(w / 3.1))
		for row = 0, 1 do
			for i = 0, n - 1 do
				local p = pen:at(-w / 2 + (i + 0.5) * w / n, 0.4 + row * 3.5, -deep + 1.6)
				p:box(2.8, 3.4, 2.2, 0, 0, 0, "cloth2", { name = "Washer" })
				p:pole(0.2, 2.1, 0, 1.4, 1.1, "metal", { rx = 90, pass = true, name = "Washer" })
				p:pole(0.24, 1.6, 0, 1.4, 1.12, if (i + row) % 4 == 1 then "accent2-" else "dark", { rx = 90, pass = true, name = "Washer" })
				p:box(1.6, 0.3, 0.1, 0.3, 2.9, 1.12, "accent-", PASS)
			end
		end
		pen:box(w * 0.5, 0.35, 1.5, 0, 1.6, -deep + 5, "plank", { name = "Bench" })
		for _, x in { -1, 1 } do
			pen:box(0.35, 1.4, 1.3, x * w * 0.2, 0.3, -deep + 5, "metal")
		end
	end,
	radios = function(pen: any, w: number, deep: number)
		local random = pen.random
		for row = 0, 2 do
			local y = 0.5 + row * 2.6
			pen:box(w - 0.8, 0.22, 2, 0, y, -deep + 1.3, "wood")
			local x = -w / 2 + 0.9
			while x < w / 2 - 2 do
				local bw, bh = random:number(1.7, 2.8), random:number(1.4, 2)
				pen:box(bw - 0.2, bh, 1.4, x + bw / 2, y + 0.22, -deep + 1.3, random:pick({ "wood+", "dark", "cloth2-", "gold-" }), goods("Radio"))
				if random:chance(0.45) then
					pen:box(bw * 0.6, bh * 0.62, 0.1, x + bw * 0.44, y + 0.22 + bh * 0.2, -deep + 2, if random:chance(0.7) then "glow2" else "window+", goods("Screen"))
				else
					pen:pole(0.12, bh * 0.6, x + bw * 0.4, y + 0.22 + bh * 0.5, -deep + 2, "dark", { rx = 90, pass = true, name = "Radio" })
				end
				x += bw
			end
		end
	end,
	noodles = function(pen: any, w: number, deep: number, o: any)
		local random = pen.random
		-- the kitchen: shelves with bowls, a great pot, paper strips with today's soups
		for row = 0, 1 do
			pen:box(w - 1, 0.22, 1.2, 0, 4.4 + row * 1.9, -deep + 0.8, "wood+")
			for i = 0, math.floor(w / 1.8) - 1 do
				pen:pole(0.55, 1.1, -w / 2 + 1.4 + i * 1.8, 4.62 + row * 1.9, -deep + 0.9, random:pick({ "white", "accent", "cloth2", "gold" }), goods("Bowl"))
			end
		end
		pen:box(w - 1, 2.8, 1.8, 0, 0.4, -deep + 1.3, "metal", { name = "Stove" })
		local pot = pen:pole(1.9, 2.4, -w * 0.24, 3.2, -deep + 1.6, "metal+", { name = "Pot" })
		pen:make("Smoke", { Opacity = 0.09, RiseVelocity = 3, Size = 0.7 }, pot)
		pen:pole(1.2, 1.8, w * 0.2, 3.2, -deep + 1.5, "metal", { name = "Pot" })
		local strips = math.floor(w / 1.7)
		for i = 0, strips - 1 do
			pen:box(0.8, 2, 0.08, -w / 2 + 1.2 + i * (w - 2.4) / (strips - 1), 8.1, -deep + 0.35, if i % 4 == 1 then "accent" else "paper", { pass = true, name = "Menu", rz = random:number(-2, 2) })
		end
		-- the counter to the street, bowls, stools
		pen:box(w - 0.6, 3, 1.1, 0, 0.3, -0.9, "wood", { name = "Counter" })
		pen:box(w, 0.4, 2.3, 0, 3.3, -0.4, "plank+", { name = "Counter" })
		local seats = math.max(3, math.floor(w / 3.4))
		for i = 0, seats - 1 do
			local x = -w / 2 + (i + 0.5) * w / seats
			pen:pole(0.7, 1.3, x + 0.2, 3.7, -0.2, if i % 2 == 0 then "accent" else "white", goods("Bowl"))
			pen:pole(0.12, 1.1, x + 0.2, 4.36, -0.2, "gold", goods("Soup"))
			pen:pole(2, 0.4, x, 0, 2.5, "dark", { name = "Stool" })
			pen:pole(0.4, 1.8, x, 2, 2.5, "accent", { name = "Stool" })
		end
		-- a short curtain; the middle is tied up
		local strips2 = math.floor(w / 2.2)
		for i = 0, strips2 - 1 do
			local mid = math.abs(i - (strips2 - 1) / 2) < 0.6
			pen:box(w / strips2 - 0.12, if mid then 1.3 else 2.3, 0.12, -w / 2 + (i + 0.5) * w / strips2, if mid then 8 else 7, 0.5, o.cloth or "cloth", { pass = true, name = "Curtain", rx = random:number(-5, 5) })
		end
		pen:roll(w, 0.2, 0, 9.3, 0.5, "wood", PASS)
	end,
}

-- W is the whole width; the opening is 9 studs high. o: kind, text, sign (painted, neon or none), look (of the neon), awning, open (no glass), deep (8)
function Fronts.shop(pen: any, W: number, o: any)
	local random = pen.random
	local kind = o.kind or random:pick(Fronts.kinds)
	local open = o.open or kind == "noodles"
	local deep = o.deep or 8
	local w = W - 1.8
	-- the room: warm walls, a lamp of its own
	pen:box(w + 0.6, 10.34, 0.5, 0, 0, -deep, "room", { name = "Wall" })
	for _, s in { -1, 1 } do
		pen:box(0.5, 10.37, deep - 0.3, s * (w / 2 + 0.1), 0, -deep / 2, "room-", { name = "Wall" })
		pen:box(1, 11.4, 1.5, s * (W / 2 - 0.5), 0, 0, "trim")
	end
	pen:box(w, 0.4, deep, 0, 0, -deep / 2, "floor", { name = "Floor" })
	pen:box(w, 0.4, deep, 0, 10, -deep / 2, "room-", { name = "Ceiling" })
	for i, x in if w > 12 then { -0.25, 0.25 } else { 0 } do
		local lamp = pen:box(w * 0.3, 0.22, 0.6, x * w, 9.76, -deep * 0.42, "flame", { name = "Light", pass = true })
		if i == 1 and o.light ~= false then
			pen:light(lamp, "Point", { color = "FFC07A", brightness = 1.8, range = 18 })
		end
	end
	ROOM[kind](pen, w, deep, o)
	for _, s in { -1, 1 } do -- the side walls are seen first by those who come along the street
		local side = pen:at(s * (w / 2 - 0.17), 0, -deep * 0.42, -s * 90)
		side:box(1.9, 2.7, 0.1, -0.9, 3.4, 0, random:pick({ "accent-", "cloth2", "accent2-" }), { pass = true, name = "Poster", rz = random:number(-2, 2) })
		side:box(1.5, 2, 0.1, 1.2, 4.2, 0, random:pick({ "gold-", "cloth2-", "wall2+" }), { pass = true, name = "Poster", rz = random:number(-2, 2) })
		side:box(4, 0.2, 0.7, 0, 7, 0.3, "wood", PASS)
	end
	if not open then
		pen:box(w, 1.5, 0.9, 0, 0, 0, "wall2-", { name = "Base" })
		pen:box(w, 7.8, 0.15, 0, 1.5, -0.1, "glass", { name = "Pane" })
		pen:box(w, 0.3, 0.5, 0, 7.4, 0, "trim")
		for _, x in { -0.26, 0.26 } do
			pen:box(0.34, 7.8, 0.5, x * w, 1.5, 0, "trim")
		end
	end
	pen:box(W - 0.02, 1.2, 1.7, 0, 9.3, 0.1, "trim", { name = "Beam" })
	pen:box(W - 0.08, 2.2, 1, 0, 10.45, -0.1, "wall2-")
	if o.awning then
		local n = math.max(5, math.floor(W / 2.4))
		for i = 0, n - 1 do
			local x = -W / 2 + (i + 0.5) * W / n
			local look = if i % 2 == 0 then o.cloth or "cloth" else "cloth2"
			pen:bar(W / n, 0.2, 4.2, x, 9, 2.5, look, { rx = 20, name = "Awning", pass = true })
			pen:bar(W / n, 0.9, 0.16, x, 7.85, 4.45, look, { name = "Awning", pass = true })
		end
	end
	local words = o.text
	if words and o.sign ~= "none" then
		if o.sign == "neon" then
			o.neon(pen:at(0, 11.7, 0.9), W - 3, 2.8, words, o.look or "glow", { light = 1.4, range = 16 })
		else
			local board = pen:bar(math.min(W - 2, 12), 1.7, 0.4, 0, 11.5, 0.6, "board", { name = "Board" })
			pen:text(board, "Back", words, { color = "FFD9A8", glow = 1, wide = 0.88, high = 0.72 })
		end
	end
	pen:shine(w * 0.92, 15, "#C27A48:Neon")
end

return { fronts = { hidden = true, shop = Fronts.shop, kinds = Fronts.kinds } }

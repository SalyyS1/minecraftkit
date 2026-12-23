--!strict
-- @part world/pieces/obby | platforms, movers, spinners, conveyors, checkpoints, lava, coins and a giant gumball machine | needs world/pen
--
-- Everything that does something has the part "Touch" with a tag: Checkpoint (Order), Kill, Bounce (Power), Conveyor (Speed),
-- Mover (To, Time), Goal, Coin (Value). The game reads tags, so a decorator places traps without code.
-- Jumps (walk speed 16, jump height 7.2): 5 studs flat are easy, 7 are hard, 8.7 is the end; 2 up costs 0.7, 4 up 1.5.
-- For all of them y is the TOP on which a player stands, when you give it.

local roblox: any = require("@lune/roblox")
local Vector3 = roblox.Vector3 :: any

local Obby: { [string]: any } = {}

local function studs(pen: any, w: number, d: number, y: number, look: string)
	-- four studs at the corners and one row on long plates: enough to read as a toy brick
	local nx: number, nz: number = math.max(1, math.floor(w / 5)), math.max(1, math.floor(d / 5))
	if nx * nz > 9 then
		nx, nz = math.min(nx, 3), math.min(nz, 3)
	end
	for i = 1, nx do
		for k = 1, nz do
			pen:pole(0.3, 1.5, -w / 2 + (i - 0.5) * w / nx, y, -d / 2 + (k - 0.5) * d / nz, look, { pass = true })
		end
	end
end
Obby.studs = { hidden = true, make = studs }

local PLATE = { w = "width (10)", d = "depth (10)", look = "look of the top (accent)", thick = "thickness (2)" }
local function options(more: { [string]: string }): { [string]: string }
	local all = table.clone(PLATE)
	for key, value in more do
		all[key] = value
	end
	return all
end

local function plate(pen: any, w: number, d: number, look: string, thick: number): any
	local top = pen:box(w, 0.7, d, 0, -0.7, 0, look)
	pen:box(w - 0.6, thick - 0.7, d - 0.6, 0, -thick, 0, look .. "-", { name = "Body" })
	return top
end

Obby.platform = {
	rise = function(o: any): number
		return o.thick or 2
	end,
	say = "A platform to jump on, with a darker body below and studs.", size = { 10, 2, 10 }, folder = "Props", options = options({ studs = "false: smooth", round = "true: a disc", base = "true: a cone of rock below it" }),
	make = function(pen: any, o: any)
		local w, d, look, thick = o.w or 10, o.d or o.w or 10, o.look or "accent", o.thick or 2
		if o.round then
			pen:pole(0.7, w, 0, -0.7, 0, look)
			pen:pole(thick - 0.7, w - 0.8, 0, -thick, 0, look .. "-", { name = "Body" })
		else
			plate(pen, w, d, look, thick)
			if o.studs ~= false then
				studs(pen, w, d, 0, look .. "+")
			end
		end
		if o.base then
			local s = math.min(w, d)
			pen:box(s * 0.8, 3, s * 0.8, 0, -thick - 2.8, 0, "rock~", { ry = 12, CanCollide = false })
			pen:box(s * 0.55, 3, s * 0.55, 0, -thick - 5.4, 0, "rock~-", { ry = 34, CanCollide = false })
			pen:box(s * 0.28, 2.6, s * 0.28, 0, -thick - 7.6, 0, "rock~-", { ry = 50, CanCollide = false })
		end
	end,
}

Obby.mover = {
	rise = 1.1,
	say = "A platform that moves to a second place and back (tag Mover, attributes To and Time).", size = { 12, 2, 12 }, folder = "Props", options = options({ to = "{ x, y, z } relative to its start ({ 24, 0, 0 })", time = "seconds for one way (3)" }),
	make = function(pen: any, o: any)
		local w, d = o.w or 12, o.d or o.w or 12
		local top = pen:box(w, 1, d, 0, -1, 0, o.look or "accent2", { name = "Touch" })
		pen:box(w * 0.7, 0.12, d * 0.7, 0, 0, 0, "white", { pass = true, name = "Mark" })
		for _, x in { -1, 1 } do
			pen:bar(w * 0.24, 0.14, d * 0.12, x * w * 0.14, 0.08, 0, o.look or "accent2", { ry = x * 40, pass = true, name = "Arrow" })
		end
		local to = o.to or { 24, 0, 0 }
		pen:tag(top, "Mover", { To = Vector3.new(to[1], to[2], to[3]), Time = o.time or 3 })
	end,
}

Obby.spinner = {
	rise = 2.2,
	say = "A bar that turns over a round floor and sweeps players off (tag Spin on Arm, Kill on the bar when kill = true).", size = { 22, 6, 22 }, folder = "Props", options = { r = "radius (11)", look = "look of the floor (accent)", speed = "turns per minute (12)", kill = "true: touching the bar costs a life", floor = "false: only the bar" },
	make = function(pen: any, o: any)
		local r = o.r or 11
		if o.floor ~= false then
			pen:pole(0.8, r * 2, 0, -0.8, 0, o.look or "accent")
			pen:pole(1.4, r * 2 - 1, 0, -2.2, 0, (o.look or "accent") .. "-", { name = "Body" })
			pen:pole(0.1, r * 1.3, 0, 0, 0, "white", { pass = true, name = "Mark" })
			pen:pole(0.14, r * 1.1, 0, 0, 0, o.look or "accent", { pass = true, name = "Mark" })
		end
		pen:pole(3.4, 2.6, 0, 0, 0, "dark")
		pen:pole(0.8, 3.2, 0, 3.4, 0, "gold")
		local arm = pen:group("Arm", 0, 2, 0, 20)
		for _, s in { -1, 1 } do
			for i = 0, 3 do
				local bar = arm:bar(r * 0.24, 1.3, 1.3, s * (1.6 + (i + 0.5) * r * 0.24), 0, 0, if i % 2 == 0 then "danger" else "white", { name = if i == 3 then "Touch" else nil })
				if o.kill then
					pen:tag(bar, "Kill", {})
				end
			end
		end
		arm:tag(arm.model, "Spin", { PerMinute = o.speed or 12, Axis = "Y" })
	end,
}

Obby.conveyor = {
	rise = 1.12,
	say = "A belt that carries players along +z (tag Conveyor, attribute Speed).", size = { 8, 1.4, 24 }, folder = "Props", options = { w = "width (8)", long = "length (24)", speed = "studs per second (14)" },
	make = function(pen: any, o: any)
		local w, long = o.w or 8, o.long or 24
		local belt = pen:box(w, 1, long, 0, -1, 0, "dark", { name = "Touch" })
		for _, x in { -1, 1 } do
			pen:box(0.7, 1.4, long + 0.4, x * (w / 2 + 0.35), -1.1, 0, "accent")
		end
		for z = -long / 2 + 2, long / 2 - 2, 4 do
			for _, x in { -1, 1 } do
				pen:bar(w * 0.36, 0.1, 0.8, x * w * 0.15, 0.03, z, "gold", { ry = x * 32, pass = true, name = "Arrow" })
			end
		end
		pen:tag(belt, "Conveyor", { Speed = o.speed or 14 })
	end,
}

Obby.checkpoint = {
	rise = 0.7,
	name = "Checkpoint", say = "A round plate with a flag that shines when it is reached (tag Checkpoint, attribute Order).", size = { 12, 11, 12 }, folder = "Marks", options = { order = "number of the checkpoint (1)", r = "radius (5.4)" },
	make = function(pen: any, o: any)
		local r = o.r or 5.4
		pen:pole(0.7, r * 2 + 1.4, 0, -0.7, 0, "white")
		local touch = pen:pole(0.24, r * 2, 0, 0, 0, "go", { name = "Touch", Transparency = 0.15 })
		pen:pole(0.3, r * 1.2, 0, 0, 0, "white", { pass = true, name = "Mark" })
		pen:pole(10, 0.45, -r + 0.2, 0, -r * 0.3, "metal", { name = "Pole" })
		pen:ball(0.9, -r + 0.2, 10.2, -r * 0.3, "gold", { pass = true })
		local flag = pen:bar(4, 2.6, 0.16, -r + 2.3, 8.4, -r * 0.3, "go", { pass = true, name = "Flag" })
		pen:text(flag, "Back", tostring(o.order or 1), { color = "FFFFFF", high = 0.9 })
		pen:text(flag, "Front", tostring(o.order or 1), { color = "FFFFFF", high = 0.9 })
		pen:tag(touch, "Checkpoint", { Order = o.order or 1 })
	end,
}

Obby.bounce = {
	say = "A round cushion that throws players up (tag Bounce, attribute Power).", size = { 10, 2, 10 }, folder = "Marks", options = { r = "radius (4.6)", power = "jump speed (90)", look = "look (accent2)" },
	make = function(pen: any, o: any)
		local r = o.r or 4.6
		pen:pole(1, r * 2 + 1.2, 0, 0, 0, "white")
		local pad = pen:pole(0.6, r * 2, 0, 0.8, 0, o.look or "accent2", { name = "Touch" })
		pen:pole(0.1, r * 1.3, 0, 1.4, 0, "white", { pass = true, name = "Mark" })
		pen:pole(0.14, r * 0.8, 0, 1.4, 0, o.look or "accent2", { pass = true, name = "Mark" })
		pen:tag(pad, "Bounce", { Power = o.power or 90 })
	end,
}

Obby.lava = {
	rise = 0.14,
	say = "A field that costs a life: glowing, with a dark rim (tag Kill).", size = { 14, 1, 14 }, folder = "Marks", options = { w = "width (12)", d = "depth (12)", light = "false: no light" },
	make = function(pen: any, o: any)
		local w, d = o.w or 12, o.d or o.w or 12
		local pool = pen:box(w, 0.6, d, 0, -0.5, 0, "danger", { name = "Touch" })
		for _, s in { -1, 1 } do
			pen:box(w + 2, 1.1, 1, 0, -0.6, s * (d / 2 + 0.5), "dark")
			pen:box(1, 1.1, d, s * (w / 2 + 0.5), -0.6, 0, "dark")
		end
		for i = 1, 3 do
			local r = pen.random
			pen:pole(0.06, r:number(1.4, 3), r:number(-w / 3, w / 3), 0.1, r:number(-d / 3, d / 3), "gold:Neon", { pass = true, name = "Bubble" })
		end
		pen:tag(pool, "Kill", {})
		if o.light ~= false then
			pen:light(pool, "Point", { brightness = 1.2, range = math.min(24, w + 8) })
		end
	end,
}

Obby.finish = {
	name = "Goal", say = "A finish arch with a checked band, flags and a glowing gate (tag Goal).", size = { 24, 20, 8 }, folder = "Marks", options = { text = "the word (FINISH)", w = "width inside (16)" },
	make = function(pen: any, o: any)
		local w = o.w or 16
		for _, x in { -1, 1 } do
			pen:box(3, 1.4, 5, x * (w / 2 + 1), 0, 0, "dark")
			for i = 0, 3 do
				pen:box(2, 3, 2, x * (w / 2 + 1), 1.4 + i * 3, 0, if i % 2 == 0 then "accent" else "white")
			end
			pen:pole(6, 0.35, x * (w / 2 + 1), 13.4, 0, "metal", { pass = true })
			pen:bar(3, 1.7, 0.14, x * (w / 2 + 1) + 1.6, 18.2, 0, if x < 0 then "accent" else "accent2", { pass = true, name = "Flag" })
		end
		local n = 10
		for r = 0, 1 do
			for i = 0, n - 1 do
				pen:box((w + 4) / n, 1.2, 1.6, -(w + 4) / 2 + (i + 0.5) * (w + 4) / n, 16.6 + r * 1.2 - 0.8, 0, if (i + r) % 2 == 0 then "dark" else "white", { pass = true })
			end
		end
		local board = pen:box(w + 4, 2.6, 1.3, 0, 13.2, 0, "accent2", { name = "Board" })
		pen:text(board, "Back", o.text or "FINISH", {})
		pen:text(board, "Front", o.text or "FINISH", {})
		local gate = pen:box(w, 11.6, 0.4, 0, 1, 0, "go", { name = "Touch", Transparency = 0.72, pass = true })
		pen:tag(gate, "Goal", {})
		pen:light(gate, "Point", { brightness = 1, range = 18 })
	end,
}

Obby.coin = {
	name = "Coin", say = "A coin that hangs in the air (tag Coin, attribute Value; the game turns it).", size = { 2.6, 5, 1 }, folder = "Marks", air = false, pass = true, free = true, options = { value = "", s = "size (2.6)", up = "height over the ground (3)" },
	make = function(pen: any, o: any)
		local s = o.s or 2.6
		local gold = pen:pole(0.4, s, 0, (o.up or 3) - 0.2, 0, "gold:Neon", { rx = 90, name = "Touch", pass = true })
		pen:pole(0.46, s * 0.72, 0, (o.up or 3) - 0.23, 0, "gold:SmoothPlastic", { rx = 90, name = "Face", pass = true })
		pen:bar(s * 0.2, s * 0.44, 0.5, 0, o.up or 3, 0, "gold+:SmoothPlastic", { name = "Mark", pass = true })
		pen:tag(gold, "Coin", {})
	end,
}

Obby.gem = {
	say = "A cut gem that floats, for rare finds.", size = { 2.4, 6, 2.4 }, folder = "Marks", pass = true, free = true, options = { look = "look (glow2)", up = "height (3.4)" },
	make = function(pen: any, o: any)
		local up, look = o.up or 3.4, o.look or "glow2"
		pen:pyramid(2.2, 1.1, 2.2, 0, up, 0, look, { pass = true, name = "Gem" })
		pen:at(0, up, 0, 0, 180):pyramid(2.2, 1.9, 2.2, 0, 0, 0, look .. "-", { pass = true, name = "Gem" })
		local heart = pen:box(0.3, 0.3, 0.3, 0, up, 0, look, { pass = true, name = "Touch" })
		pen:light(heart, "Point", { brightness = 1, range = 12 })
	end,
}

Obby.pillar = {
	say = "A tall block column whose top is a platform, for towers and gaps.", size = { 8, 30, 8 }, folder = "Buildings", options = { w = "width (8)", high = "height (24)", look = "look (accent)", stripes = "false: one colour" },
	make = function(pen: any, o: any)
		local w, high, look = o.w or 8, o.high or 24, o.look or "accent"
		local n = math.max(2, math.floor(high / 6))
		for i = 0, n - 1 do
			pen:box(w - (if i % 2 == 0 then 0 else 0.8), high / n, w - (if i % 2 == 0 then 0 else 0.8), 0, i * high / n, 0, if o.stripes == false or i % 2 == 0 then look else "white")
		end
		pen:box(w + 1, 1, w + 1, 0, high, 0, "white")
		studs(pen, w, w, high + 1, "white-")
	end,
}

Obby["giant-gumball"] = {
	say = "A gumball machine as tall as a house: the landmark of a toy world.", size = { 34, 70, 34 }, folder = "Buildings", flat = 4, options = { text = "words on the front (1 WISH)", balls = "how many balls (34)" },
	make = function(pen: any, o: any)
		local random = pen.random
		pen:pole(3, 32, 0, 0, 0, "white")
		pen:pole(3, 27, 0, 3, 0, "accent")
		for i = 0, 7 do
			pen:at(0, 0, 0, i * 45):pole(0.6, 2.2, 0, 3, 14.4, "white-", { pass = true })
		end
		pen:box(19, 21, 19, 0, 6, 0, "roof")
		pen:box(20.4, 1.6, 20.4, 0, 6, 0, "white")
		pen:box(20.4, 1.6, 20.4, 0, 26, 0, "white")
		for _, x in { -1, 1 } do
			for _, z in { -1, 1 } do
				pen:box(2, 20, 2, x * 9, 6.6, z * 9, "accent")
			end
		end
		-- the front: a slot, a handle, an opening with a ball
		local f = pen:at(0, 0, 9.5)
		local sign = f:box(11, 3.4, 0.6, 0, 21.4, 0.2, "board", { name = "Board" })
		f:text(sign, "Back", o.text or "1 WISH", {})
		f:pole(1, 7, 0, 15.6, 0.4, "white", { rx = 90, name = "Dial" })
		f:bar(6.4, 1.5, 1.4, 0, 15.6, 1.5, "accent", { rz = 28, name = "Handle" })
		f:box(8, 6, 1, 0, 7.2, 0.2, "white", { name = "Hatch" })
		f:box(6.4, 4.8, 1.1, 0, 7.6, 0.3, "dark", { name = "Hatch" })
		f:ball(4, 0.6, 9.4, 1.4, "accent2", { name = "Gum" })
		-- the other sides: a large badge, so that nobody looks at an empty wall
		for i = 1, 3 do
			local s = pen:at(0, 16.4, 0, i * 90):at(0, 0, 9.5)
			s:pole(0.7, 13, 0, -0.35, 0.1, "white", { rx = 90, name = "Badge" })
			s:pole(0.8, 11, 0, -0.4, 0.2, "accent", { rx = 90, name = "Badge" })
			for k = 0, 2 do
				s:bar(6, 2, 0.6, 0, 0, 0.6, "white", { rz = k * 60, name = "Star" })
			end
			s:ball(3.4, 0, 0, 0.7, ({ "roof", "accent2", "leaf3" })[i], { name = "Star" })
		end
		-- the glass ball full of gum
		pen:pole(2.4, 17, 0, 27.6, 0, "accent")
		local c = pen:at(0, 43, 0)
		for i = 1, o.balls or 34 do
			-- fill the lower two thirds of the ball, the outer layer first: that is what one sees
			local up = random:number(-0.95, 0.42)
			local r = math.sqrt(1 - up * up) * 12.2
			local a = i * 2.399
			local near = if i % 4 == 0 then 0.6 else 0.93
			local s = random:number(4, 5.2)
			c:ball(s, math.cos(a) * r * near, up * 12.4, math.sin(a) * r * near, ({ "roof", "accent", "accent2", "leaf", "leaf3", "white", "shirt~" })[i % 7 + 1], { pass = true, name = "Gum" })
		end
		c:ball(31, 0, 0, 0, "glass", { Transparency = 0.72, name = "Glass", Material = pen:look("glass").Material })
		pen:pole(3, 15, 0, 57, 0, "roof")
		pen:pole(1.4, 17, 0, 56.4, 0, "white")
		pen:pole(2, 9, 0, 60, 0, "accent")
		pen:ball(5, 0, 63.6, 0, "white")
	end,
}

Obby.slide = {
	say = "A straight toy slide with a ladder at the back.", size = { 9, 18, 34 }, folder = "Buildings", options = { high = "height (15)", look = "colour of the slide (accent)" },
	make = function(pen: any, o: any)
		local high, look = o.high or 15, o.look or "accent"
		local long = high * 1.7
		pen:box(8, 1, 6, 0, high - 1, -long / 2 - 1, "white")
		for _, x in { -1, 1 } do
			for _, z in { -1, 1 } do
				pen:box(1.2, high + (if z < 0 then 4 else -0.4), 1.2, x * 3.6, 0, -long / 2 - 1 + z * 2.5, "accent2")
			end
			pen:beam({ x * 3.1, high + 0.8, -long / 2 + 2 }, { x * 3.1, 1.8, long / 2 }, 1.8, 0.7, look .. "-")
		end
		pen:beam({ 0, high - 0.2, -long / 2 + 2 }, { 0, 0.8, long / 2 }, 0.7, 5.8, look, { name = "Slide" })
		pen:box(5.8, 0.7, 4, 0, 0.45, long / 2 + 1.6, look, { name = "Slide" })
		for i = 1, math.floor(high / 1.6) do
			pen:box(6.4, 0.5, 0.7, 0, i * 1.6 - 0.4, -long / 2 - 4.1, "white")
		end
	end,
}

return Obby

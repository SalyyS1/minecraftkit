--!strict
-- @part world/pieces/houses | houses for six styles, a shop and a barn, with doors, windows, roofs and a furnished room | needs world/pen, world/pieces/shared
--
-- w:put("house", ...) takes the house of the style; every house also has its own name. All look to +z.
-- Common options: w, d (outer size), door = "open" | "shut", inside = false (no furniture, warm windows, cheaper),
-- text (a name on a board), chimney = false, roof = a look ("roof2").
-- Measures: door 5 x 8.4, room 10.5 to 12 high, walls 0.9 thick, floor 1 to 1.6 above the ground with steps of 0.8.

local roblox: any = require("@lune/roblox")
local Shared = require("./shared")
local Props = require("./props")
local Lamps = require("./lamps")
local Color3 = roblox.Color3 :: any

local Houses: { [string]: any } = {}
local window, door, roof, steps, rail, framed = Shared.window, Shared.door, Shared.roof, Shared.steps, Shared.rail, Shared.framed

local COMMON = {
	w = "width", d = "depth", door = "open or shut (open when furnished)", inside = "false: no furniture, warm windows, fewer parts", text = "a name on a board", chimney = "false: none", roof = "look of the roof",
}
local function options(more: { [string]: string }?): { [string]: string }
	local all = table.clone(COMMON)
	for key, value in more or {} do
		all[key] = value
	end
	return all
end

local function openDoor(o: any): number
	if o.door == "shut" or (o.inside == false and o.door ~= "open") then
		return 0
	end
	return 82
end

local function smoking(pen: any, x: number, y: number, z: number)
	local pot = pen:pole(1.2, 1.3, x, y, z, "brick-", { name = "Chimney pot" })
	pen:make("Smoke", { Color = Color3.fromRGB(214, 209, 203), Opacity = 0.09, RiseVelocity = 4, Size = 1.4 }, pot)
end

-- Furniture for a room of w x d with its floor at the pen. kind: home, shop, inn
local function furnish(foot: any, up: number, w: number, d: number, high: number, kind: string)
	local random = foot.random
	local pen = foot:at(0, up, 0) -- the top of the floor
	if kind == "shop" then
		Props.counter.make(pen:at(-w * 0.1, 0, -d * 0.12), { w = math.min(9, w - 7) })
		Props.shelf.make(pen:at(-w / 2 + 4.5, 0, -d / 2 + 1.4), { goods = "jars" })
		Props.shelf.make(pen:at(w / 2 - 4.5, 0, -d / 2 + 1.4), { goods = "books" })
		Props.barrel.make(pen:at(w / 2 - 2.6, 0, d / 2 - 3.4), { full = "accent" })
	else
		Props.rug.make(pen:at(0, 0, 0.5), { w = math.min(9, w - 9), d = 6 })
		Props.table.make(pen:at(w / 2 - 6, 0, 0.4, 90), { w = 6 })
		Props.bed.make(pen:at(-w / 2 + 3.4, 0, -d / 2 + 5.4), {})
		Props.shelf.make(pen:at(0.6, 0, -d / 2 + 1.5), {})
		if kind == "home" and d > 14 then
			Props.crate.make(pen:at(-w / 2 + 2.8, 0, d / 2 - 3, random:number(-14, 14)):sized(0.7), {})
		end
	end
	foot:box(w, 0.7, 0.8, 0, high - 0.1, 0, "wood", { name = "Beam" })
	Lamps["ceiling-lamp"].make(foot:at(0, high - 0.06, 0), { cord = 1.4, kind = "lantern", range = math.max(w, d) + 2, light = 1.4 })
end

-- ----------------------------------------------------------------------------------------------- island: plaster and wood

Houses.cottage = {
	say = "A plaster cottage with a wooden porch, shutters, flower boxes and a tiled roof.", size = { 30, 24, 27 }, folder = "Buildings", flat = 10,
	options = options({ porch = "false: only steps", wall = "look of the walls (wall)" }),
	make = function(pen: any, o: any, w: any)
		local W, D, H = o.w or 24, o.d or 17, 10.5
		local lit = o.inside == false
		local wall, look = o.wall or "wall", o.roof or "roof"
		pen = pen:dressed({ wall = wall, roof = look })
		pen:box(W + 1.2, 3.4, D + 1.2, 0, -2, 0, "base")
		pen:box(W - 1, 0.3, D - 1, 0, 1.3, 0, "floor")
		local b = pen:at(0, 1.4, 0)
		-- walls with their holes; every side is a pen that looks outwards
		local front, back, left, right = b:at(0, 0, D / 2 - 0.45), b:at(0, 0, -D / 2 + 0.45, 180), b:at(-W / 2 + 0.45, 0, 0, -90), b:at(W / 2 - 0.45, 0, 0, 90)
		local x1 = W / 2 - 5.2
		front:wall(W, H, 0.9, "wall", { { -x1 - 2.3, -x1 + 2.3, 3, 7.4 }, { -2.5, 2.5, 0, 8.4 }, { x1 - 2.3, x1 + 2.3, 3, 7.4 } })
		back:wall(W, H, 0.9, "wall", { { -x1 - 2.2, -x1 + 2.2, 3, 7.4 }, { x1 - 2.2, x1 + 2.2, 3, 7.4 } })
		left:wall(D - 1.8, H, 0.9, "wall", { { -2.6, 2.6, 3, 7.4 } })
		right:wall(D - 1.8, H, 0.9, "wall", { { -2.6, 2.6, 3, 7.4 } })
		for _, x in { -x1, x1 } do
			window(front:at(x, 3, 0.45), 4.6, 4.4, { lit = lit, shutters = true, box = true })
			window(back:at(x, 3, 0.45), 4.4, 4.4, { lit = lit })
		end
		window(left:at(0, 3, 0.45), 5.2, 4.4, { lit = lit })
		window(right:at(0, 3, 0.45), 5.2, 4.4, { lit = lit, shutters = true })
		door(front:at(0, 0, 0.45), 5, 8.4, { open = openDoor(o), lamp = true, light = o.inside ~= false })
		-- posts at the corners, a beam under the roof, a board at the foot
		for _, x in { -1, 1 } do
			for _, z in { -1, 1 } do
				pen:box(1.2, H + 0.1, 1.2, x * (W / 2 - 0.35), 1.4, z * (D / 2 - 0.35), "trim")
			end
			b:box(1.05, 0.9, D, x * (W / 2 - 0.4), H - 0.7, 0, "trim")
			b:box(1.05, 0.6, D, x * (W / 2 - 0.4), 0, 0, "trim-")
		end
		for _, z in { -1, 1 } do
			b:box(W, 0.9, 1.05, 0, H - 0.7, z * (D / 2 - 0.4), "trim")
		end
		-- the roof, with a round window in each gable
		local top = b:at(0, H, 0)
		local rise = roof(top, W, D, { over = 3, side = 2.2, rows = 6 })
		for _, x in { -1, 1 } do
			local eye = top:at(x * W / 2, 2.4, 0, x * 90)
			eye:pole(0.5, 2.8, 0, 0, 0, "trim", { rx = 90 })
			eye:pole(0.6, 2, 0, 0, 0, if lit then "window" else "glass", { rx = 90, name = "Pane" })
		end
		if o.chimney ~= false then
			local cx, cz = W / 2 - 5, -D / 4
			top:box(2.8, rise + 2.6, 2.8, cx, 0.4, cz, "brick")
			top:box(3.5, 0.7, 3.5, cx, rise + 3, cz, "base")
			smoking(top, cx, rise + 3.6, cz)
		end
		-- the porch
		if o.porch ~= false then
			local deep = 6
			local deck = pen:at(0, 1.46, D / 2 + deep / 2 + 0.3)
			for i = 0, math.floor(W / 3) - 1 do
				deck:box(2.9, 0.4, deep, -W / 2 + 1.5 + i * W / math.floor(W / 3), -0.4, 0, "plank~")
			end
			for _, x in { -W / 2 + 0.6, -3.7, 3.7, W / 2 - 0.6 } do
				deck:box(1, 9.2, 1, x, -2.4, deep / 2 - 0.6, "trim")
			end
			deck:box(W, 0.7, 0.8, 0, 6.8, deep / 2 - 0.6, "trim")
			rail(deck, { -W / 2 + 0.6, 0, deep / 2 - 0.6 }, { -3.7, 0, deep / 2 - 0.6 }, { high = 2.8, bars = "|", look = "trim", first = false, last = false })
			rail(deck, { 3.7, 0, deep / 2 - 0.6 }, { W / 2 - 0.6, 0, deep / 2 - 0.6 }, { high = 2.8, bars = "|", look = "trim", first = false, last = false })
			Shared.lean(deck:at(0, 9.6, -deep / 2 - 0.2), W + 2, deep + 1.6, { pitch = 18, rows = 3 })
			steps(deck:at(0, -0.08, deep / 2 - 0.2), 6.4, 2, { up = 0.72, look = "plank" })
			Props.bench.make(deck:at(-W / 2 + 6, 0, -1.6):sized(0.85), {})
			Props.barrel.make(deck:at(W / 2 - 2.6, 0, -1.2):sized(0.7), {})
		else
			steps(pen:at(0, 1.4, D / 2 + 0.6), 7, 2, { up = 0.72 })
		end
		if o.text then
			framed(front:at(0, 11.4, if o.porch ~= false then 7.6 else 0.9), 9, 2, o.text, {})
		end
		if o.inside ~= false then
			furnish(b, 0.2, W - 1.8, D - 1.8, H, if o.text then "shop" else "home")
			b:box(W - 1.6, 0.3, D - 1.6, 0, H, 0, "ceiling", { CastShadow = false })
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- hearth: stone below, timber above

-- One face of a timber frame: posts, rails and braces over plaster. The pen stands at the foot of the wall, outside.
local function timber(pen: any, long: number, high: number, bays: number, holes: { [number]: boolean })
	local t = 0.75
	pen:box(long, t, 0.35, 0, 0, 0.1, "frame")
	pen:box(long, t, 0.35, 0, high - t, 0.1, "frame")
	for i = 0, bays do
		pen:box(t, high, 0.42, -long / 2 + t / 2 + i * (long - t) / bays, 0, 0.12, "frame")
	end
	local bay = (long - t) / bays
	for i = 1, bays do
		if not holes[i] then
			local x = -long / 2 + t / 2 + (i - 0.5) * bay
			local side = if i <= bays / 2 then 1 else -1
			pen:beam({ x - side * (bay / 2 - 0.3), 0.5, 0.1 }, { x + side * (bay / 2 - 0.3), high - 0.5, 0.1 }, 0.6, 0.3, "frame")
		end
	end
end

Houses["timber-house"] = {
	say = "A tall house: stone below, timber and plaster above that juts out, a steep roof with a dormer.", size = { 27, 39, 25 }, folder = "Buildings", flat = 10,
	options = options({ dormer = "false: none", sign = "text on a hanging sign", floors = "1 or 2 upper floors (1)" }),
	make = function(pen: any, o: any)
		local W, D = o.w or 23, o.d or 18
		local H1, H2 = 10.6, 9.6
		local lit = o.inside == false
		pen = pen:dressed({ roof = o.roof or "roof", trim = "frame" })
		pen:box(W + 1.4, 3, D + 1.4, 0, -2, 0, "base-")
		pen:box(W - 1.6, 0.3, D - 1.6, 0, 0.85, 0, "floor")
		local b = pen:at(0, 1, 0)
		local front, back, left, right = b:at(0, 0, D / 2 - 0.6), b:at(0, 0, -D / 2 + 0.6, 180), b:at(-W / 2 + 0.6, 0, 0, -90), b:at(W / 2 - 0.6, 0, 0, 90)
		local dx = o.doorAt or -W * 0.17
		local wx = W * 0.24
		front:wall(W, H1, 1.2, "base", { { dx - 2.6, dx + 2.6, 0, 8.6 }, { wx - 2.8, wx + 2.8, 3, 7.4 } })
		back:wall(W, H1, 1.2, "base", { { -2.4, 2.4, 3.4, 7.2 } })
		left:wall(D - 2.4, H1, 1.2, "base", { { -2.2, 2.2, 3.4, 7.2 } })
		right:wall(D - 2.4, H1, 1.2, "base", { { -2.2, 2.2, 3.4, 7.2 } })
		-- single stones that stand out break the flat wall
		local random = pen.random
		for i = 1, 9 do
			local face = ({ front, left, right })[i % 3 + 1]
			local long = if i % 3 == 0 then W else D - 3
			local x, y = random:number(-long / 2 + 1, long / 2 - 1), random:number(0.4, H1 - 2)
			if not (face == front and (math.abs(x - dx) < 4.2 or math.abs(x - wx) < 4)) and not (face ~= front and math.abs(x) < 3.6) then
				face:box(random:number(1.4, 2.6), random:number(0.8, 1.2), 0.4 + i * 0.045, x, y, 0.5, "stone~", { pass = true, name = "Stone" })
			end
		end
		window(front:at(wx, 3, 0.6), 5.6, 4.4, { lit = lit, box = true })
		window(back:at(0, 3.4, 0.6), 4.8, 3.8, { lit = lit })
		window(left:at(0, 3.4, 0.6), 4.4, 3.8, { lit = lit })
		window(right:at(0, 3.4, 0.6), 4.4, 3.8, { lit = lit })
		door(front:at(dx, 0, 0.6), 5.2, 8.6, { open = openDoor(o), lamp = true, light = o.inside ~= false })
		steps(pen:at(dx, 1, D / 2 + 0.7), 7, 1, { up = 1, deep = 2.2, look = "stone" })
		-- the upper floor juts out over beam ends
		local over = 1.3
		local y = H1
		local floors = o.floors or 1
		local w2, d2 = W, D
		for f = 1, floors do
			w2, d2 = W + over * 2 * f, D + over * 2 * f
			local u = b:at(0, y, 0)
			u:box(w2, 0.9, d2, 0, 0, 0, "frame")
			for i = 0, 6 do
				local x = -w2 / 2 + 1 + i * (w2 - 2) / 6
				u:box(0.7, 0.8, 1.6, x, -0.8, d2 / 2 - 0.9, "frame-", { pass = true })
				u:box(0.7, 0.8, 1.6, x, -0.8, -d2 / 2 + 0.9, "frame-", { pass = true })
			end
			local v = u:at(0, 0.9, 0)
			local faces = { v:at(0, 0, d2 / 2 - 0.45), v:at(0, 0, -d2 / 2 + 0.45, 180), v:at(-w2 / 2 + 0.45, 0, 0, -90), v:at(w2 / 2 - 0.45, 0, 0, 90) }
			local bay = (w2 - 0.75) / 5
			faces[1]:wall(w2, H2, 0.9, "wall", { { -bay * 1 - 1.8, -bay * 1 + 1.8, 2.6, 6.8 }, { bay * 1 - 1.8, bay * 1 + 1.8, 2.6, 6.8 } })
			faces[2]:wall(w2, H2, 0.9, "wall")
			faces[3]:wall(d2 - 1.8, H2, 0.9, "wall", { { -1.8, 1.8, 2.6, 6.8 } })
			faces[4]:wall(d2 - 1.8, H2, 0.9, "wall", { { -1.8, 1.8, 2.6, 6.8 } })
			timber(faces[1]:at(0, 0, 0.45), w2, H2, 5, { [2] = true, [4] = true, [3] = true })
			timber(faces[2]:at(0, 0, 0.45), w2, H2, 4, {})
			timber(faces[3]:at(0, 0, 0.45), d2, H2, 3, { [2] = true })
			timber(faces[4]:at(0, 0, 0.45), d2, H2, 3, { [2] = true })
			window(faces[1]:at(-bay, 2.6, 0.45), 3.6, 4.2, { lit = lit or f > 0, shutters = true })
			window(faces[1]:at(bay, 2.6, 0.45), 3.6, 4.2, { lit = lit or f > 0, shutters = true })
			window(faces[3]:at(0, 2.6, 0.45), 3.6, 4.2, { lit = true })
			window(faces[4]:at(0, 2.6, 0.45), 3.6, 4.2, { lit = true })
			y += H2 + 0.9
		end
		local top = b:at(0, y, 0)
		local pitch = pen.style.shapes.pitch or 52
		if pitch < 45 then
			pitch = 50
		end
		local rise = roof(top, w2, d2, { pitch = pitch, over = 1.8, side = 1.6, rows = 6, flare = true })
		for _, x in { -1, 1 } do -- timber in the gables
			local g = top:at(x * w2 / 2, 0, 0, x * 90)
			g:box(0.7, rise - 1.6, 0.35, 0, 0, 0.1, "frame")
			g:box(d2 * 0.52, 0.6, 0.35, 0, rise * 0.42, 0.1, "frame")
			g:beam({ -d2 * 0.24, 0.3, 0.1 }, { 0, rise * 0.42, 0.1 }, 0.5, 0.3, "frame")
			g:beam({ d2 * 0.24, 0.3, 0.1 }, { 0, rise * 0.42, 0.1 }, 0.5, 0.3, "frame")
		end
		if o.dormer ~= false then
			local slope = math.tan(math.rad(pitch))
			local out = d2 / 2 - 2.6 -- how far from the ridge its face stands
			local foot = rise - out * slope
			local d = top:at(w2 * 0.06, foot, 0)
			d:box(5.4, 5.4, out - 1, 0, 0, (out + 1) / 2, "wall")
			d:box(5.8, 0.6, 0.6, 0, 4.9, out, "frame")
			window(d:at(0, 1, out), 3.2, 3.4, { lit = true, shutters = false })
			for _, x in { -1, 1 } do
				d:box(0.6, 5.4, 0.6, x * 2.6, 0, out - 0.1, "frame")
				d:bar(0.45, 4.7, out + 1.2, x * 1.85, 6.75, (out + 1.6) / 2, "roof", { rz = x * 48, name = "Roof" })
			end
			d:gable(5.4, 2.5, 0.5, 0, 5.4, out - 0.25, "wall")
			d:bar(0.7, 0.6, out + 1.6, 0, 8.35, (out + 1.6) / 2, "roof-")
		end
		if o.chimney ~= false then
			-- the chimney climbs the outside of the house
			local c = pen:at(-w2 / 2 - 1, 0, -D * 0.12)
			c:box(3.4, 11, 4.6, 0, -1, 0, "stone")
			c:box(2.6, y + rise * 0.72 - 10, 3.2, 0.1, 10, 0, "stone~")
			c:box(3.3, 0.8, 3.9, 0.1, y + rise * 0.72, 0, "stone-")
			smoking(c, 0.1, y + rise * 0.72 + 0.7, 0)
		end
		if o.sign or o.text then
			local s = front:at(-W / 2 + 1.4, 9, 0.8)
			s:box(0.4, 0.4, 4.4, 0, 0.9, 2, "dark", { pass = true })
			for _, z in { 1.2, 3.6 } do
				s:box(0.12, 0.8, 0.12, 0, 0.2, z, "dark", { pass = true })
			end
			local board = s:box(0.35, 2.4, 3.4, 0, -2.2, 2.4, "board", { name = "Board", pass = true })
			s:box(0.5, 0.3, 3.8, 0, 0.1, 2.4, "wood", { pass = true })
			s:box(0.5, 0.3, 3.8, 0, -2.4, 2.4, "wood", { pass = true })
			s:text(board, "Right", o.sign or o.text, {})
			s:text(board, "Left", o.sign or o.text, {})
		end
		if o.inside ~= false then
			furnish(b, 0.15, W - 2.4, D - 2.4, H1, if o.text then "shop" else "home")
			Props.stove.make(b:at(-W / 2 + 3, 0, -D * 0.1, 90):sized(0.8), {})
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- lantern: logs

Houses.cabin = {
	say = "A log cabin with a steep roof, a stone chimney, a porch and warm windows.", size = { 27, 26, 25 }, folder = "Buildings", flat = 10,
	options = options({ porch = "false: only a step", stairs = "" }),
	make = function(pen: any, o: any)
		local W, D, H = o.w or 22, o.d or 16, 10.4
		local lit = o.inside == false
		pen = pen:dressed({ roof = o.roof or "roof" })
		pen:box(W + 0.6, 3, D + 0.6, 0, -1.8, 0, "base")
		pen:box(W - 1, 0.3, D - 1, 0, 1.1, 0, "floor")
		local b = pen:at(0, 1.2, 0)
		local logs = 8
		local thick = H / logs
		local doorLeft, doorRight = -2.6, 2.6
		-- logs cross at the corners: the walls of the long side lie half a log higher
		local function wall(face: any, long: number, holes: { { number } }, lift: number)
			for i = 0, logs - 1 do
				local y = (i + 0.5) * thick + lift
				local x = -long / 2 - 1
				for _, hole in holes do
					if y > hole[3] and y < hole[4] then
						if hole[1] - x > 0.3 then
							face:roll(hole[1] - x, thick + 0.14, (x + hole[1]) / 2, y, 0, "wall~", { name = "Log" })
						end
						x = hole[2]
					end
				end
				face:roll(long / 2 + 1 - x, thick + 0.14, (x + long / 2 + 1) / 2, y, 0, "wall~", { name = "Log" })
			end
		end
		local front, back, left, right = b:at(0, 0, D / 2 - 0.65), b:at(0, 0, -D / 2 + 0.65, 180), b:at(-W / 2 + 0.65, 0, 0, -90), b:at(W / 2 - 0.65, 0, 0, 90)
		local wx = W / 2 - 4.6
		wall(front, W - 1.3, { { -wx - 2, -wx + 2, 3, 7.2 }, { doorLeft, doorRight, 0, 8.2 }, { wx - 2, wx + 2, 3, 7.2 } }, 0)
		wall(back, W - 1.3, { { -2.4, 2.4, 3, 7.2 } }, 0)
		wall(left, D - 1.3, {}, thick * 0.5)
		wall(right, D - 1.3, { { -2.4, 2.4, 3, 7.2 } }, thick * 0.5)
		for _, x in { -wx, wx } do
			window(front:at(x, 3, 0.7), 4, 4.2, { lit = lit, shutters = true })
		end
		window(back:at(0, 3, 0.7), 4.8, 4.2, { lit = lit })
		window(right:at(0, 3, 0.7), 4.8, 4.2, { lit = lit })
		door(front:at(0, 0, 0.6), 5.2, 8.2, { open = openDoor(o), lamp = o.porch == false, light = o.inside ~= false })
		local top = b:at(0, H + 0.2, 0)
		local rise = roof(top, W, D, { over = 2.6, side = 2.2, rows = 5, ends = "wall2", edge = "frame" })
		for _, x in { -1, 1 } do
			local g = top:at(x * W / 2, 0, 0, x * 90)
			g:box(3.6, 3.4, 0.3, 0, 1.4, 0.05, "frame")
			g:box(2.8, 2.6, 0.5, 0, 1.8, 0.1, "window", { name = "Pane" })
			g:box(0.25, 2.6, 0.62, 0, 1.8, 0.12, "frame", { pass = true })
		end
		if o.chimney ~= false then
			local c = pen:at(-W / 2 - 1.1, 0, 1)
			c:box(3.6, 7, 5.4, 0, -1, 0, "stone")
			c:box(2.9, H + rise - 2, 3.6, 0.2, 6, 0, "stone~")
			c:box(3.6, 0.8, 4.3, 0.2, H + rise + 4, 0, "stone-")
			for i = 1, 6 do
				c:box(pen.random:number(1, 1.9), 0.9, 0.5, pen.random:number(-1, 1), pen.random:number(0, 5), 2.5 + i * 0.05, "stone~", { pass = true, name = "Stone" })
			end
			smoking(c, 0.2, H + rise + 4.7, 0)
		end
		if o.porch ~= false then
			local deep = 6.4
			local deck = pen:at(0, 1.26, D / 2 + deep / 2)
			for i = 0, 7 do
				deck:box(W / 8 - 0.1, 0.4, deep, -W / 2 + (i + 0.5) * W / 8, -0.4, 0, "plank~")
			end
			for _, x in { -W / 2 + 0.7, -4, 4, W / 2 - 0.7 } do
				deck:pole(10, 0.9, x, -1.8, deep / 2 - 0.8, "trunk")
				if math.abs(x) > 5 then
					deck:beam({ x, 5.6, deep / 2 - 0.8 }, { x * 0.82, 7.8, deep / 2 - 0.8 }, 0.45, 0.45, "trunk", { pass = true })
				end
			end
			deck:roll(W + 1, 0.9, 0, 8.4, deep / 2 - 0.8, "trunk")
			rail(deck, { -W / 2 + 0.7, 0, deep / 2 - 0.8 }, { -4, 0, deep / 2 - 0.8 }, { high = 2.8, bars = "x", look = "wood", first = false, last = false })
			rail(deck, { 4, 0, deep / 2 - 0.8 }, { W / 2 - 0.7, 0, deep / 2 - 0.8 }, { high = 2.8, bars = "x", look = "wood", first = false, last = false })
			Shared.lean(deck:at(0, 10.6, -deep / 2 - 0.4), W + 2.6, deep + 2, { pitch = 19, rows = 3 })
			steps(deck:at(0, -0.4, deep / 2 - 0.2), 6, 1, { up = 0.7, look = "plank" })
			Lamps["ceiling-lamp"].make(deck:at(-5.6, 8.2, 0.4), { cord = 0.6, kind = "lantern", light = 1.8, range = 22 })
			Props["wood-pile"].make(deck:at(W / 2 - 4.6, 0, -1.4):sized(0.7), {})
		else
			steps(pen:at(0, 1.2, D / 2 + 0.2), 6.4, 1, { up = 1, deep = 2.4, look = "stone" })
		end
		if o.text then
			framed(front:at(0, 11.8, if o.porch ~= false then 8.2 else 1.1), 9, 2, o.text, {})
		end
		if o.inside ~= false then
			furnish(b, 0.2, W - 2.6, D - 2.6, H, if o.text then "shop" else "home")
			Props.stove.make(b:at(-W / 2 + 3, 0, 1, 90):sized(0.8), {})
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- sunny: big toy blocks

Houses["toy-house"] = {
	say = "A toy house with a steep roof in one colour, thick frames and round windows in the gables.", size = { 24, 27, 23 }, folder = "Buildings", flat = 6,
	options = options({ wall = "wall or wall2 (one of both)" }),
	make = function(pen: any, o: any)
		local random = pen.random
		local W, D, H = o.w or 20, o.d or 16, 11
		local wall = o.wall or (if random:chance(0.55) then "wall2" else "wall")
		pen = pen:dressed({ wall = wall, roof = o.roof or "roof" })
		pen:box(W + 2, 1, D + 2, 0, -0.2, 0, "curb")
		pen:box(W - 1, 0.2, D - 1, 0, 0.8, 0, "floor")
		local b = pen:at(0, 0.8, 0)
		local front, back, left, right = b:at(0, 0, D / 2 - 0.6), b:at(0, 0, -D / 2 + 0.6, 180), b:at(-W / 2 + 0.6, 0, 0, -90), b:at(W / 2 - 0.6, 0, 0, 90)
		local dx, wx = -W * 0.2, W * 0.24
		front:wall(W, H, 1.2, "wall", { { dx - 2.8, dx + 2.8, 0, 8.6 }, { wx - 2.7, wx + 2.7, 3.2, 8.2 } })
		back:wall(W, H, 1.2, "wall")
		left:wall(D - 2.4, H, 1.2, "wall", { { -2.6, 2.6, 3.2, 8.2 } })
		right:wall(D - 2.4, H, 1.2, "wall", { { -2.6, 2.6, 3.2, 8.2 } })
		local function pane(face: any, x: number, w: number)
			local p = face:at(x, 3.2, 0.6)
			p:bar(w, 5, 0.2, 0, 2.5, -0.5, "glass", { name = "Pane" })
			p:box(w + 1.6, 0.8, 1.6, 0, 4.9, 0, "trim")
			p:box(w + 1.6, 0.8, 1.9, 0, -0.7, 0.1, "trim")
			for _, s in { -1, 1 } do
				p:box(0.8, 5, 1.4, s * (w / 2 + 0.2), 0, 0, "trim")
			end
			p:box(0.5, 5, 0.5, 0, 0, -0.3, "trim")
		end
		pane(front, wx, 5.4)
		pane(left, 0, 5.2)
		pane(right, 0, 5.2)
		door(front:at(dx, 0, 0.6), 5.6, 8.6, { open = openDoor(o) })
		-- a striped awning over the door
		for i = 0, 3 do
			front:bar(1.9, 0.4, 3.6, dx - 2.85 + i * 1.9, 9.9, 1.9, if i % 2 == 0 then "roof2" else "white", { rx = 18, name = "Awning" })
		end
		b:box(W + 0.6, 1, D + 0.6, 0, H, 0, "trim")
		b:box(W + 0.2, 0.8, D + 0.2, 0, 0, 0, "base", { name = "Foot" })
		local top = b:at(0, H + 1, 0)
		-- a steep roof in two or three broad bands, half of the house
		local rise = roof(top, W, D, { over = 2.6, side = 2, rows = 3, thick = 0.8, ends = "wall", edge = "frame", ridge = "frame" })
		local eye = top:at(0, rise * 0.3, 0)
		for _, x in { -1, 1 } do
			local e = eye:at(x * W / 2, 0, 0, x * 90)
			e:pole(0.6, 4, 0, 0, -0.2, "trim", { rx = 90 })
			e:pole(0.7, 2.8, 0, 0, -0.1, "window", { rx = 90, name = "Pane" })
		end
		if o.chimney ~= false then
			top:box(3, rise + 1.6, 3, W / 2 - 4, 0, -D * 0.24, "base")
			top:box(3.8, 1, 3.8, W / 2 - 4, rise + 1.6, -D * 0.24, "trim")
		end
		if o.text then
			local board = front:bar(9.6, 2.6, 0.7, 0, H + 3.4, 2.4, "board", { name = "Board" })
			front:bar(10.6, 3.6, 0.5, 0, H + 3.4, 2.2, "white")
			front:text(board, "Back", o.text, {})
		end
		if o.inside ~= false then
			furnish(b, 0.2, W - 2.4, D - 2.4, H, if o.text then "shop" else "home")
		end
	end,
}

-- ----------------------------------------------------------------------------------------------- a shop for every style, and a barn

Houses.shop = {
	say = "A shop with a wide window, a striped awning, a name and a furnished inside.", size = { 26, 20, 22 }, folder = "Buildings", flat = 8,
	options = options({ goods = "what stands outside: fruit, fish, potions, bread, toys", color = "colour of the letters" }),
	make = function(pen: any, o: any, w: any)
		local W, D, H = o.w or 24, o.d or 17, 12
		local lit = o.inside == false
		pen:box(W + 1, 2.6, D + 1, 0, -1.8, 0, "base")
		pen:box(W - 1, 0.3, D - 1, 0, 0.6, 0, "floor")
		local b = pen:at(0, 0.8, 0)
		local front, back, left, right = b:at(0, 0, D / 2 - 0.5), b:at(0, 0, -D / 2 + 0.5, 180), b:at(-W / 2 + 0.5, 0, 0, -90), b:at(W / 2 - 0.5, 0, 0, 90)
		local dx, wx = W * 0.29, -W * 0.15
		local ww = W * 0.56
		front:wall(W, H, 1, "wall", { { wx - ww / 2, wx + ww / 2, 2.4, 8.4 }, { dx - 2.6, dx + 2.6, 0, 8.4 } })
		back:wall(W, H, 1, "wall", { { -7.4, -3.4, 3.4, 7.4 }, { 3.4, 7.4, 3.4, 7.4 } })
		for _, x in { -5.4, 5.4 } do
			window(back:at(x, 3.4, 0.5), 4, 4, { lit = lit, shutters = true })
		end
		back:box(1, H, 0.5, 0, 0, 0.6, "trim")
		left:wall(D - 2, H, 1, "wall", { { -2.4, 2.4, 3.2, 7.6 } })
		right:wall(D - 2, H, 1, "wall", { { -2.4, 2.4, 3.2, 7.6 } })
		local pane = front:at(wx, 2.4, 0.5)
		pane:bar(ww, 6, 0.14, 0, 3, -0.4, if lit then "window" else "glass", { name = "Pane" })
		pane:box(ww + 1, 0.6, 1.5, 0, -0.5, 0.1, "trim")
		pane:box(ww + 1, 0.6, 1.3, 0, 5.9, 0, "trim")
		for i = 0, 3 do
			pane:box(0.4, 6, 0.9, -ww / 2 + i * ww / 3, 0, -0.1, "trim")
		end
		window(left:at(0, 3.2, 0.5), 4.8, 4.4, { lit = lit })
		window(right:at(0, 3.2, 0.5), 4.8, 4.4, { lit = lit })
		door(front:at(dx, 0, 0.5), 5.2, 8.4, { open = openDoor(o), glass = true })
		steps(pen:at(dx, 0.8, D / 2 + 0.5), 6.4, 1, { up = 0.7, deep = 1.8 })
		for _, x in { -1, 1 } do
			b:box(1.3, H, 1.3, x * (W / 2 - 0.4), 0, D / 2 - 0.3, "trim")
		end
		-- awning and name
		local n = 8
		for i = 0, n - 1 do
			local x = -W / 2 + (i + 0.5) * W / n
			local look = if i % 2 == 0 then "cloth" else "cloth2"
			front:bar(W / n, 0.25, 5.2, x, 8.9, 2.7, look, { rx = 24, name = "Awning" })
			front:bar(W / n, 1, 0.22, x, 7.4, 5.05, look, { name = "Awning", pass = true })
		end
		-- the name stands in front of the eaves, over the awning, where one can read it from below
		local bw = math.min(W - 6, 17)
		local board = front:box(bw, 2.4, 0.5, 0, 9.9, 2.3, "board", { name = "Board" })
		front:box(bw + 0.8, 0.4, 0.8, 0, 12.3, 2.3, "trim")
		front:box(bw + 0.8, 0.4, 0.8, 0, 9.5, 2.3, "trim")
		for _, x in { -bw * 0.34, bw * 0.34 } do
			front:box(0.4, 0.4, 2, x, 11, 1.2, "frame", { pass = true })
		end
		front:text(board, "Back", o.text or w.style.names[1] or "SHOP", { color = o.color, glow = if w.style.id == "neon" then 2 else nil, wide = 0.8 })
		local flat = w.style.shapes.roof == "flat"
		if flat then
			b:box(W + 1, 1.2, D + 1, 0, H, 0, "roof")
			b:box(W + 1.4, 0.6, 0.8, 0, H + 1.2, D / 2 + 0.1, "trim")
		else
			roof(b:at(0, H, 0), W, D, { over = 1.6, side = 1.4, rows = 5, pitch = math.min(50, w.style.shapes.pitch or 50), look = o.roof or "roof2" })
		end
		-- goods in front of the window
		local random = pen.random
		for i = 0, 2 do
			local c = pen:at(wx - 4.6 + i * 4.2, 0, D / 2 + 3, random:number(-6, 6))
			c:box(3, 1.6, 2.4, 0, 0, 0, "plank~")
			local tray = c:at(0, 1.7, 0.1, 0, 14)
			tray:box(3.1, 0.6, 2.5, 0, 0, 0, "wood")
			for k = 0, 7 do
				tray:ball(0.75, -1.1 + (k % 4) * 0.72, 0.75, -0.5 + (k // 4) * 0.8, ({ "accent", "gold", "leaf2" })[i + 1] .. "~", { pass = true })
			end
		end
		if o.inside ~= false then
			furnish(b, 0.1, W - 2, D - 2, H, "shop")
		end
	end,
}

Houses.barn = {
	say = "A red barn with a big double door, white boards and hay.", size = { 34, 31, 30 }, folder = "Buildings", flat = 10, options = options(),
	make = function(pen: any, o: any)
		local W, D, H = o.w or 30, o.d or 24, 13
		pen = pen:dressed({ wall = o.looks and o.looks.wall or "cloth:WoodPlanks", roof = o.roof or "dark:RoofShingles", trim = "white:WoodPlanks" })
		pen:box(W + 1, 2.4, D + 1, 0, -1.8, 0, "base")
		-- the gable looks to the front, so the house is turned by a quarter inside
		local b = pen:at(0, 0.6, 0, 90)
		local L, S = D, W
		local front, back, left, right = b:at(-L / 2 + 0.5, 0, 0, -90), b:at(L / 2 - 0.5, 0, 0, 90), b:at(0, 0, S / 2 - 0.5), b:at(0, 0, -S / 2 + 0.5, 180)
		front:wall(S, H, 1, "wall", { { -5.6, 5.6, 0, 11 } })
		back:wall(S, H, 1, "wall")
		left:wall(L - 2, H, 1, "wall")
		right:wall(L - 2, H, 1, "wall")
		local open = openDoor(o)
		for _, side in { -1, 1 } do
			local hinge = front:group("Door", side * 5.6, 0, 0.6, side * (if open > 0 then 100 else 0))
			hinge:box(5.5, 10.8, 0.5, -side * 2.75, 0.1, 0, "wall+", { name = "Leaf" })
			hinge:box(5.4, 0.7, 0.7, -side * 2.75, 0.2, 0, "trim")
			hinge:box(5.4, 0.7, 0.7, -side * 2.75, 10.22, 0, "trim")
			hinge:beam({ -side * 0.4, 0.8, 0.1 }, { -side * 5.1, 10.2, 0.1 }, 0.7, 0.5, "trim")
			hinge:beam({ -side * 0.4, 10.2, 0.1 }, { -side * 5.1, 0.8, 0.1 }, 0.7, 0.5, "trim")
			hinge:tag(hinge.model, "Door", { Open = open > 0 })
		end
		for _, s in { -1, 1 } do
			front:box(1, 11.4, 1.4, s * 6, 0, 0.1, "trim")
			front:box(1, H, 1.3, s * (S / 2 - 0.4), 0, 0.1, "trim")
		end
		front:box(13, 1.06, 1.4, 0, 10.94, 0.1, "trim")
		local top = b:at(0, H, 0)
		local rise = roof(top, L, S, { pitch = 40, over = 2, side = 1.8, rows = 5, thick = 0.7 })
		local hatch = front:at(0, H + 2.4, 0.5)
		hatch:box(5, 5, 0.4, 0, 0, 0, "dark")
		for _, s in { -1, 1 } do
			hatch:box(0.7, 5.6, 0.7, s * 2.6, -0.3, 0.1, "trim")
			hatch:box(5.8, 0.7, 0.7, 0, 2.4 + s * 2.6, 0.1, "trim")
		end
		hatch:box(4, 1.4, 1.2, 0, 0, 0.2, "hay", { pass = true })
		front:box(0.7, 0.7, 5, 0, H + rise - 2.4, 2, "wood")
		Props.hay.make(pen:at(-8, 0.6, -4, 20), {})
		Props.hay.make(pen:at(7, 0.6, -6, -30), {})
		for _, z in { -D * 0.28, 0, D * 0.28 } do -- beams across the inside carry the roof
			pen:box(W - 1.6, 0.9, 0.9, 0, H - 0.6, z, "wood", { name = "Beam" })
		end
		Lamps["ceiling-lamp"].make(pen:at(0, H - 0.5, 0), { cord = 2, kind = "lantern", light = 1.6, range = 30 })
	end,
}

return Houses

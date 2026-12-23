--!strict
-- @part world/pieces/shared | building parts that many pieces use: window, door, roof, steps, rails, framed text | needs world/pen
--
-- These are helpers for people who write pieces, not pieces themselves. Every helper takes a pen that already stands
-- in the right place: a window stands at the foot of its hole on the OUTER face of the wall and looks out (+z).

local roblox: any = require("@lune/roblox")
local Shape = require("../base/shape")
local Solid = require("../base/solid") :: any
local NumberSequence, NumberSequenceKeypoint = roblox.NumberSequence :: any, roblox.NumberSequenceKeypoint :: any

local Shared = {}

local tan, rad, cos, max, floor = math.tan, math.rad, math.cos, math.max, math.floor

-- Values over the life of a particle: { {0, 1}, {0.5, 0}, {1, 1} }
function Shared.sequence(points: { { number } }): any
	local list = {}
	for _, p in points do
		table.insert(list, (NumberSequenceKeypoint.new(p[1], p[2])))
	end
	return NumberSequence.new(list)
end

-- A straight way through points, for things that people walk on.
function Shared.line(points: { { number } }): any
	return Shape.way(points)
end

-- A board with a frame and real letters, hanging free with its middle at the pen.
function Shared.framed(pen: any, w: number, h: number, words: string, o: any): any
	local board = pen:bar(w, h, 0.4, 0, 0, 0, o.board or "board", { name = "Board" })
	local edge = o.edge or "wood"
	pen:bar(w + 0.5, 0.35, 0.65, 0, h / 2, 0, edge)
	pen:bar(w + 0.5, 0.35, 0.65, 0, -h / 2, 0, edge)
	pen:bar(0.35, h, 0.65, -w / 2, 0, 0, edge)
	pen:bar(0.35, h, 0.65, w / 2, 0, 0, edge)
	pen:text(board, "Back", words, { font = o.font, color = o.color, glow = o.glow })
	if o.both then
		pen:text(board, "Front", words, { font = o.font, color = o.color, glow = o.glow })
	end
	return board
end

-- A window in a hole of w x h. o: lit (a warm pane that hides the room), shutters, box (flowers), cross, trim
function Shared.window(pen: any, w: number, h: number, o: any)
	local trim = o.trim or "trim"
	pen:bar(w, h, 0.14, 0, h / 2, -0.45, if o.lit then "window" else "glass", { name = "Pane" })
	for _, x in { -1, 1 } do
		pen:box(0.45, h + 0.3, 1.1, x * (w / 2 + 0.05), -0.15, -0.05, trim)
	end
	pen:box(w + 1, 0.5, 1.2, 0, h - 0.05, 0, trim)
	pen:box(w + 1.4, 0.4, 1.7, 0, -0.35, 0.15, trim)
	if o.cross ~= false then
		pen:box(0.2, h, 0.3, 0, 0, -0.35, trim)
		if h > 3 then
			pen:bar(w, 0.2, 0.3, 0, h * 0.56, -0.35, trim)
		end
	end
	if o.shutters then
		for _, x in { -1, 1 } do
			local s = pen:at(x * (w / 2 + 1.25), -0.1, 0.42, x * -7)
			s:box(1.7, h + 0.3, 0.28, 0, 0, 0, "shutter")
			s:box(1.7, 0.3, 0.42, 0, h * 0.78, 0, "shutter-", { pass = true })
			s:box(1.7, 0.3, 0.42, 0, h * 0.14, 0, "shutter-", { pass = true })
		end
	end
	if o.box then
		local random = pen.random
		pen:box(w + 0.4, 0.85, 1.1, 0, -1.25, 0.75, "wood")
		local n = max(3, floor(w / 1.1))
		for i = 1, n do
			local x = -w / 2 + (i - 0.5) * w / n
			pen:bar(1.1, 0.8, 1, x, -0.25, 0.8, "leaf~", { rx = random:number(-25, 25), ry = random:number(0, 90), pass = true, name = "Leaves" })
			pen:bar(0.5, 0.5, 0.5, x + random:number(-0.2, 0.2), 0.3 + random:number(0, 0.2), 1, "flower~", { rx = 35, ry = random:number(0, 90), pass = true })
		end
	end
end

-- A door in a hole of w x h. o: open (degrees, 0 = shut), leaf (look), double, lamp, light, glass,
-- reach (how far the arm of the lamp goes back to find a round or slanted wall, 0.4)
-- The leaf is an own model with the tag Door, so that a script can turn it.
function Shared.door(pen: any, w: number, h: number, o: any)
	local trim = o.trim or "trim"
	for _, x in { -1, 1 } do
		pen:box(0.7, h + 0.4, 1.5, x * (w / 2 + 0.25), 0, 0, trim)
	end
	pen:box(w + 2, 0.86, 1.7, 0, h - 0.06, 0.05, trim)
	local leaves = if o.double then { -1, 1 } else { 1 }
	local lw = if o.double then w / 2 else w
	for _, side in leaves do
		local hinge = pen:group("Door", if o.double then side * w / 2 else -w / 2, 0, -0.3, if o.double then side * -(o.open or 0) else (o.open or 0))
		local mid = if o.double then -side * lw / 2 else lw / 2
		hinge:box(lw - 0.1, h - 0.12, 0.4, mid, 0.05, 0, o.leaf or "door", { name = "Leaf" })
		if o.glass then
			hinge:box(lw - 1.2, h * 0.5, 0.46, mid, h * 0.42, 0, "glass", { name = "Pane" })
		else
			for i = 0, 1 do
				hinge:box(lw - 1.3, h * 0.36, 0.56, mid, h * (0.1 + i * 0.44), 0, (o.leaf or "door") .. "+")
			end
		end
		hinge:ball(0.42, mid + (if o.double then -side else 1) * (lw / 2 - 0.6), h * 0.46, 0.4, "gold", { pass = true, name = "Knob" })
		hinge:tag(hinge.model, "Door", { Open = (o.open or 0) > 20 })
	end
	if o.lamp then
		local x = w / 2 + 1.5
		local reach = o.reach or 0.4
		pen:box(0.25, 0.25, 0.9 + reach, x, h - 1.2, 0.5 - reach / 2, "dark", { pass = true })
		pen:box(0.95, 0.2, 0.95, x, h - 1.4, 1, "dark", { pass = true })
		local lamp = pen:box(0.65, 0.95, 0.65, x, h - 2.35, 1, "glow", { name = "Lamp", pass = true })
		pen:box(0.95, 0.15, 0.95, x, h - 2.5, 1, "dark", { pass = true })
		if o.light ~= false then
			pen:light(lamp, "Point", { brightness = 1.5, range = 16 })
		end
	end
end

-- A gable roof whose ridge runs along x, over walls of w x d. The pen stands on top of the walls, in the middle.
-- o: pitch, over (eaves), side (verge), look, rows, thick, flare (the lowest row turns up), ends (look of the gable triangles)
-- tiles = false: boards also in a style that lays tiles. Gives the height of the ridge above the pen.
function Shared.roof(pen: any, w: number, d: number, o: any): number
	local pitch, over, side = o.pitch or pen.style.shapes.pitch or 40, o.over or 3, o.side or 2.2
	local look, rows, thick = o.look or "roof", o.rows or 5, o.thick or 0.55
	local rise = tan(rad(pitch)) * d / 2
	if pen.style.shapes.tiles and o.tiles ~= false then -- laid tile by tile, with a little sag (styles with "tiles": true)
		return Solid.tiles(pen, w, d, { rise = rise, over = over, side = side, sag = 0.5, swing = 0.12, rows = rows + 1, tile = 5, look = look, edge = o.edge or "trim", ends = if o.ends == nil then "wall" else o.ends, frame = false, rafters = false, boards = 3, caps = 3, far = o.far })
	end
	if o.ends ~= false then
		for _, x in { -1, 1 } do
			pen:at(x * (w / 2 - 0.45), 0, 0, 90):gable(d, rise, 0.9, 0, 0, 0, o.ends or "wall")
		end
	end
	local slope = (d / 2 + over) / cos(rad(pitch))
	local row = slope / rows
	for _, z in { 1, -1 } do
		local plane = pen:at(0, rise + thick * 0.6, 0, if z > 0 then 0 else 180, pitch)
		for i = 1, rows do
			local low = i == rows and o.flare
			plane:bar(w + side * 2, thick, row + 0.5, 0, 0.12 - 0.02 * i + (if low then 0.22 else 0), (i - 0.5) * row, look .. "~", { rx = if low then -13 else -2.2, name = "Roof" })
		end
		if o.verge ~= false then
			for _, x in { -1, 1 } do
				plane:bar(1, thick + 0.75, slope + 0.5, x * (w / 2 + side), 0.02, slope / 2, o.edge or "trim", { name = "Edge" })
			end
		end
	end
	pen:bar(w + side * 2 + 1.2, 0.9, 1.3, 0, rise + thick * 1.35, 0, o.ridge or (look .. "-"))
	return rise + thick
end

-- A small roof that leans against a wall (porch, awning). The pen stands at the wall, at the height of its upper edge.
function Shared.lean(pen: any, w: number, deep: number, o: any)
	local pitch, rows = o.pitch or 20, o.rows or 3
	local slope = deep / cos(rad(pitch))
	local row = slope / rows
	local plane = pen:at(0, 0, 0, 0, pitch)
	for i = 1, rows do
		plane:bar(w, 0.4, row + 0.4, 0, 0.1 - 0.02 * i, (i - 0.5) * row, (o.look or "roof") .. "~", { rx = -2, name = "Roof" })
	end
end

-- Steps down from the pen towards +z: n steps, each `up` high and `deep` deep.
function Shared.steps(pen: any, w: number, n: number, o: any)
	local up, deep = o.up or 0.8, o.deep or 1.5
	for i = 1, n do
		pen:box(w + (i - 1) * (o.wider or 0), up * (n - i + 1) - up * 0, deep + 0.05, 0, -up * n, (i - 0.5) * deep, o.look or "base", { name = "Step" })
	end
end

-- A rail between two points of the pen, with posts. o: high (3), every (6), look, bars ("x", "|" or "-")
function Shared.rail(pen: any, a: { number }, b: { number }, o: any)
	local high, look = o.high or 3, o.look or "wood"
	local dx, dy, dz = b[1] - a[1], b[2] - a[2], b[3] - a[3]
	local long = math.sqrt(dx * dx + dz * dz)
	local n = max(1, floor(long / (o.every or 6) + 0.5))
	local function at(t: number, up: number): { number }
		return { a[1] + dx * t, a[2] + dy * t + up, a[3] + dz * t }
	end
	for i = 0, n do
		if not (i == 0 and o.first == false) and not (i == n and o.last == false) then
			local p = at(i / n, 0)
			pen:box(1, high + 0.35, 1, p[1], p[2], p[3], look)
		end
	end
	pen:beam(at(0, high - 0.1), at(1, high - 0.1), 0.6, 0.66, look)
	if o.bars == "x" then
		for i = 0, n - 1 do
			pen:beam(at(i / n, 0.4), at((i + 1) / n, high - 0.2), 0.25, 0.25, look, { pass = true })
			pen:beam(at(i / n, high - 0.2), at((i + 1) / n, 0.4), 0.25, 0.25, look, { pass = true })
		end
	elseif o.bars == "|" then
		pen:beam(at(0, 0.5), at(1, 0.5), 0.25, 0.3, look)
		local m = max(2, floor(long / 1.6))
		for i = 1, m - 1 do
			local p = at(i / m, 0.5)
			pen:box(0.4, high - 0.6, 0.4, p[1], p[2], p[3], look, { pass = true })
		end
	else
		pen:beam(at(0, high * 0.48), at(1, high * 0.48), 0.6, 0.5, look)
	end
end

return Shared

--!strict
-- @part world/plate | flat ground made of parts: checks, slabs, tiles, planks, with a cliff below or a rim around | needs world/pen
--
--   w:plate{ size = { 240, 240 }, pattern = "checks", tile = 16 }
--   w:plate{ x = 0, z = -150, size = { 60, 60 }, y = 12, pattern = "tiles", under = "cliff" }
--
-- x, z     the middle                     y       height of the TOP (0)
-- size     { wide, deep }                 turn    degrees
-- pattern  checks, slabs, tiles, planks, plain    tile  size of one field (16)
-- looks    { "grass", "grass2" }: main shade, second shade, joints
-- under    "cliff": the plate floats like an island, rock and soil hang below it
-- rim      { look, high, wide }: a border around it
-- thick    studs of the body (3)          round   true: a disc of size[1] (pattern plain or rings)

local roblox: any = require("@lune/roblox")
local Pen = require("./pen")
local Instance, CFrame = roblox.Instance :: any, roblox.CFrame :: any

local Plate = {}

-- Rows of stones with shifted joints. Every stone is a part, so keep the fields large.
local function slabs(pen: any, w: number, d: number, tile: number, look: string, random: any, deep: number)
	local rows = math.max(1, math.floor(d / tile + 0.5))
	local rowDeep = d / rows
	for r = 1, rows do
		local z = -d / 2 + (r - 0.5) * rowDeep
		local x = -w / 2
		local first = true
		while x < w / 2 - 0.01 do
			local long = tile * random:number(0.8, 1.7) * (if first and r % 2 == 0 then 0.6 else 1)
			first = false
			if w / 2 - x - long < tile * 0.5 then
				long = w / 2 - x
			end
			pen:box(long - 0.22, deep, rowDeep - 0.22, x + long / 2, -deep + random:number(-0.06, 0.02), z, look .. "~")
			x += long
		end
	end
end

function Plate.make(w: any, o: any): any
	local style = w.style
	local size = o.size or { 256, 256 }
	local wide, deep = size[1], size[2] or size[1]
	local x, z, y, turn = o.x or 0, o.z or 0, o.y or 0, o.turn or 0
	local random = w.row:fork("plate", x, z, y, wide)
	local model = Instance.new("Model")
	model.Name = o.name or "Plate"
	local pen = Pen.new(model, CFrame.new(x, y, z) * CFrame.Angles(0, math.rad(turn), 0), style, random)
	local own = style.ground or {}
	local pattern = o.pattern or own.pattern or "checks"
	local looks = o.looks or own.looks or { "grass", "grass2", "soil" }
	local a, b, c = looks[1], looks[2] or looks[1], looks[3] or looks[2] or looks[1]
	local tile, thick = o.tile or own.tile or 16, o.thick or 3

	if o.round then
		pen:pole(thick, wide, 0, -thick, 0, a, { name = "Ground" })
		if pattern == "rings" then
			pen:pole(0.12, wide * 0.72, 0, 0, 0, b, { name = "Ground" })
			pen:pole(0.24, wide * 0.4, 0, 0, 0, a, { name = "Ground" })
		end
	elseif pattern == "checks" then
		-- one body in the first shade; every second field is a thin plate on top of it
		pen:box(wide, thick, deep, 0, -thick, 0, a, { name = "Ground" })
		local nx, nz = math.max(1, math.floor(wide / tile + 0.5)), math.max(1, math.floor(deep / tile + 0.5))
		local tx, tz = wide / nx, deep / nz
		for i = 1, nx do
			for k = 1, nz do
				if (i + k) % 2 == 0 then
					pen:box(tx, 0.14, tz, -wide / 2 + (i - 0.5) * tx, 0, -deep / 2 + (k - 0.5) * tz, b, { name = "Field" })
				end
			end
		end
	elseif pattern == "tiles" then
		pen:box(wide, thick, deep, 0, -thick - 0.3, 0, c)
		local nx, nz = math.max(1, math.floor(wide / tile + 0.5)), math.max(1, math.floor(deep / tile + 0.5))
		local tx, tz = wide / nx, deep / nz
		for i = 1, nx do
			for k = 1, nz do
				local odd = random:chance(o.odd or 0.18)
				pen:box(tx - 0.3, 0.4, tz - 0.3, -wide / 2 + (i - 0.5) * tx, -0.4, -deep / 2 + (k - 0.5) * tz, if odd then b else a, { name = "Tile" })
			end
		end
	elseif pattern == "slabs" then
		pen:box(wide, thick, deep, 0, -thick - 0.35, 0, c)
		slabs(pen, wide, deep, tile, a, random, 0.5)
	elseif pattern == "planks" then
		local n = math.max(1, math.floor(wide / (o.board or 3)))
		local bw = wide / n
		for i = 1, n do
			pen:box(bw - 0.12, 0.6, deep + random:number(-0.6, 0.6), -wide / 2 + (i - 0.5) * bw, -0.6 + random:number(-0.05, 0.03), 0, a .. "~", { name = "Plank" })
		end
		pen:box(wide - 1, 0.8, 1.2, 0, -1.4, -deep * 0.32, c)
		pen:box(wide - 1, 0.8, 1.2, 0, -1.4, deep * 0.32, c)
	else
		pen:box(wide, thick, deep, 0, -thick, 0, a, { name = "Ground" })
	end

	if o.under == "cliff" then
		-- layers that get smaller: turf, soil, rock, and a few teeth of rock
		local soil, rock = o.soil or "soil", o.rock or "rock"
		local at, ww, dd = -thick, wide, deep
		local layers = o.layers or 4
		for i = 1, layers do
			local high = (o.cliff or 30) / layers * random:number(0.8, 1.25)
			ww *= random:number(0.78, 0.9)
			dd *= random:number(0.78, 0.9)
			local look = if i <= math.ceil(layers * 0.4) then soil else rock
			local sx, sz = random:number(-0.03, 0.03) * wide, random:number(-0.03, 0.03) * deep
			if o.round then
				pen:pole(high + 0.5, ww, sx, at - high, sz, look .. "~", { CanCollide = false })
			else
				pen:box(ww, high + 0.5, dd, sx, at - high, sz, look .. "~", { ry = random:number(-2, 2), CanCollide = false })
			end
			-- blocks at the edge of each layer break the straight line
			for _ = 1, o.teeth or 5 do
				local side = random:whole(1, 4)
				local t = random:number(-0.42, 0.42)
				local s = random:number(0.12, 0.24) * math.min(ww, dd)
				local px, pz = if side <= 2 then (if side == 1 then -0.47 else 0.47) * ww else t * ww, if side <= 2 then t * dd else (if side == 3 then -0.47 else 0.47) * dd
				pen:box(s, high * random:number(0.5, 1.1), s * random:number(0.7, 1.2), sx + px * 0.96, at - high * random:number(0.9, 1.15), sz + pz * 0.96, look .. "~", { ry = random:number(-14, 14), CanCollide = false })
			end
			at -= high
		end
	end

	local rim = o.rim
	if rim then
		local look, high, rw = rim.look or "curb", rim.high or 1.2, rim.wide or 2
		for _, side in { -1, 1 } do
			pen:box(wide + rw * 2, high + thick * 0.6, rw, 0, -thick * 0.6, side * (deep / 2 + rw / 2), look)
			pen:box(rw, high + thick * 0.6, deep, side * (wide / 2 + rw / 2), -thick * 0.6, 0, look)
		end
	end

	if w.ground then -- no grass grows through boards and stones that lie on terrain
		local under = w.style.terrain.shore or "Ground"
		if o.round then
			w.ground:paint({ material = under, x = x, z = z, r = wide / 2 + 1, ragged = 0.4 })
		else
			w.ground:paint({ material = under, x = x, z = z, w = wide + 1.6, d = deep + 1.6, turn = turn, ragged = 0.4 })
		end
	end
	model.Parent = w.folders.Ground
	local top = y + (if pattern == "checks" then 0.07 else 0)
	table.insert(w.decks, { x = x, z = z, y = top, hw = wide / 2, hd = deep / 2, turn = turn, round = o.round, far = if o.round then (wide / 2) ^ 2 else (wide / 2) ^ 2 + (deep / 2) ^ 2 + 1, model = model, under = o.under, rim = o.rim ~= nil })
	return model
end

return Plate

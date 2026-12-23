--!strict
-- @part world/ways | paths and roads: pressed into terrain, or laid of slabs, planks, stones, asphalt | needs world/pen, world/shape
--
--   w:path({ { 0, 120 }, { 4, 60 }, { -10, 10 } }, { width = 12 })                      -- the kind of the style
--   w:path({ { -100, 0 }, { 0, 0 }, { 60, 60 } }, { kind = "road", width = 26, walk = 10 })
--
-- Where a way meets the lawn stands a kerb: stones of different length, a stud high (Ways.borders, made when all ways are known,
-- so that it stays open where ways cross and at squares, bridges and doors). kerb = false leaves it away, style.path.kerb changes it.
--
-- kind   ground   terrain: another material, levelled and a little deeper
--        slabs    big flat stones with joints                  stones   single steps in the grass
--        planks   boards across the way                        strip    one smooth band with a border
--        paving   uneven flat stones in dark earth; all ways and squares of this kind melt into one floor (base/paving.luau)
--        road     asphalt with lane marks, curbs and sidewalks (walk = width of one sidewalk)
-- width  walking width, 10 to 16 for a main way (two players pass at 10)
-- round  false keeps the corners of the points (roads); otherwise the way swings through them

local roblox: any = require("@lune/roblox")
local Pen = require("./pen")
local Shape = require("./shape")
local Paving = require("./paving") :: any
local Instance, CFrame = roblox.Instance :: any, roblox.CFrame :: any

local Ways = {}
local abs = math.abs

-- Points moved to the side of a way: + is to the right of the walking direction.
local function beside(points: { { number } }, by: number): { { number } }
	local out = {}
	for i = 1, #points do
		local a, b, c = points[math.max(i - 1, 1)], points[i], points[math.min(i + 1, #points)]
		local dx, dz = c[1] - a[1], c[2] - a[2]
		local l = math.sqrt(dx * dx + dz * dz)
		dx, dz = dx / l, dz / l
		-- on a corner the offset line lies further out
		local far = 1
		if i > 1 and i < #points then
			local ux, uz = b[1] - a[1], b[2] - a[2]
			local ul = math.sqrt(ux * ux + uz * uz)
			far = 1 / math.max(0.4, (ux * dx + uz * dz) / ul)
		end
		out[i] = { b[1] - dz * by * far, b[2] + dx * by * far }
	end
	return out
end
Ways.beside = beside

-- A band of boxes with round joints. Same look everywhere, so the overlaps cannot be seen.
local function band(pen: any, points: { { number } }, width: number, high: number, y: number, look: any, name: string, joints: boolean?, extra: any?)
	for i = 1, #points - 1 do
		local a, b = points[i], points[i + 1]
		local dx, dz = b[1] - a[1], b[2] - a[2]
		local long = math.sqrt(dx * dx + dz * dz)
		if long > 0.05 then
			local e = { ry = math.deg(math.atan2(dx, dz)), name = name }
			for key, value in extra or {} do
				e[key] = value
			end
			pen:box(width, high, long, (a[1] + b[1]) / 2, y, (a[2] + b[2]) / 2, look, e)
		end
		if joints ~= false and i > 1 then
			local e = { name = name }
			for key, value in extra or {} do
				e[key] = value
			end
			pen:pole(high, width, a[1], y, a[2], look, e)
		end
	end
end
Ways.band = band

function Ways.make(w: any, given: { { number } }, o: any)
	local style = w.style
	local own = style.path or {}
	local kind = o.kind or own.kind or (if w.ground then "ground" else "slabs")
	local width = o.width or own.width or 12
	local points = if o.round == false or (kind == "road" and o.round ~= true) then given else Shape.curve(given, if kind == "ground" then 6 else 8)
	local way = Shape.way(points)
	table.insert(w.ways, { way = way, width = width + (if kind == "road" then 2 * (o.walk or 10) else 0), kind = kind, points = points, main = o.main ~= false, kerb = if o.kerb == false or kind == "road" or kind == "stones" or kind == "planks" or kind == "paving" then false else true, y = o.y })
	local random = w.row:fork("way", given[1][1], given[1][2], given[#given][1], given[#given][2])
	local model = Instance.new("Model")
	model.Name = o.name or (if kind == "road" then "Road" else "Path")
	local pen = Pen.new(model, CFrame.new(0, 0, 0), style, random)
	local function level(x: number, z: number): number
		return o.y or w:height(x, z) or 0
	end

	if kind == "ground" then
		if not w.ground then
			error('A path of the kind "ground" needs terrain (w:land). On plates use slabs, planks, stones, strip or road.', 0)
		end
		w.ground:way(points, width, { material = o.material or style.terrain.path or "Ground", even = o.even, sink = o.sink, soft = o.soft, ragged = o.ragged })
	elseif kind == "paving" then
		if w.ground then
			w.ground:way(points, width + 1, { even = o.even, sink = 0, soft = o.soft, ragged = 0.3, material = style.terrain.shore or "Ground" })
		end
		Paving.add(w, { points = points, wide = width })
	elseif kind == "slabs" then
		local look, tile = o.look or own.look or "path", o.tile or own.tile or 6
		local y = level(points[1][1], points[1][2])
		band(pen, points, width - 0.2, 0.42, y - 0.31, look .. "-", "Bed") -- joints show stone, not lawn
		local rows = math.max(1, math.floor(way.long / tile + 0.5))
		local across = math.max(1, math.floor(width / tile + 0.5))
		for r = 1, rows do
			local x, z, turn = way:at((r - 0.5) * way.long / rows)
			local a = math.rad(turn)
			local shift = if r % 2 == 0 then 0.5 else 0
			local n = across + (if shift > 0 then 1 else 0)
			for i = 1, n do
				local x0 = math.max(-width / 2, -width / 2 + (i - 1 - shift) * width / across)
				local x1 = math.min(width / 2, -width / 2 + (i - shift) * width / across)
				if x1 - x0 > 0.6 and not random:chance(o.holes or 0) then
					local off = (x0 + x1) / 2
					local px, pz = x + math.cos(a) * off, z - math.sin(a) * off
					pen:box(x1 - x0 - 0.2, 0.5, way.long / rows - 0.2, px, level(px, pz) - 0.3 + (r % 2) * 0.045 + random:number(-0.01, 0.01), pz, look .. "~", { ry = turn + random:number(-0.7, 0.7) })
				end
			end
		end
	elseif kind == "planks" then
		local look, tile = o.look or own.look or "plank", o.tile or 2.2
		local n = math.max(1, math.floor(way.long / tile))
		for r = 1, n do
			local x, z, turn = way:at((r - 0.5) * way.long / n)
			pen:box(width + random:number(-0.6, 0.6), 0.4, way.long / n - 0.14, x, level(x, z) - 0.1, z, look .. "~", { ry = turn + random:number(-1.6, 1.6), name = "Plank" })
		end
	elseif kind == "stones" then
		local look, step = o.look or own.look or "stone", o.tile or 4.4
		local at = 1
		while at < way.long do
			local x, z, turn = way:at(at)
			local a = math.rad(turn)
			local off = random:number(-width / 2, width / 2) * 0.35
			local px, pz = x + math.cos(a) * off, z - math.sin(a) * off
			pen:box(random:number(2.6, 4.2), 0.5, random:number(2.2, 3.2), px, level(px, pz) - 0.28, pz, look .. "~", { ry = turn + random:number(-24, 24), name = "Step stone" })
			at += step * random:number(0.85, 1.2)
		end
	elseif kind == "strip" then
		local look = o.look or own.look or "path"
		local y = level(points[1][1], points[1][2])
		if o.border ~= false then
			band(pen, points, width + 1.6, 0.3, y - 0.12, o.border or own.border or "curb", "Border")
		end
		band(pen, points, width, 0.3, y - 0.04, look, "Path")
	elseif kind == "road" then
		local y = level(points[1][1], points[1][2])
		local walk, curb = o.walk or 10, 0.7
		band(pen, points, width, 0.4, y - 0.3, o.look or "asphalt", "Road")
		if walk > 0 then
			for _, side in { -1, 1 } do
				band(pen, beside(points, side * (width / 2 + 0.5)), 1, curb + 0.35, y - 0.3, "curb", "Curb")
				local line = beside(points, side * (width / 2 + 1 + walk / 2))
				band(pen, line, walk, curb + 0.25, y - 0.3, "walk", "Sidewalk")
				table.insert(w.decks, { strip = Shape.way(line), half = walk / 2 + 0.5, y = y + curb - 0.05 })
				-- joints of the sidewalk: thin dark lines every few studs make it read as slabs
				local own2 = Shape.way(line)
				for s = 4, own2.long - 4, 8 do
					local x, z, turn = own2:at(s)
					pen:box(walk - 0.4, 0.05, 0.16, x, y - 0.05 + curb, z, "walk--", { ry = turn, pass = true })
				end
			end
		end
		if o.lines ~= false then
			local s = 5
			while s < way.long - 5 do
				local x, z, turn = way:at(s)
				pen:box(0.8, 0.06, 5, x, y + 0.13, z, "line", { ry = turn, pass = true })
				s += 11
			end
		end
	else
		error(`There is no path kind "{kind}". There are: ground, paving, slabs, planks, stones, strip, road`, 0)
	end

	if #model:GetChildren() > 0 then
		model.Parent = w.folders.Paths
	end
end

-- A row of stones along points { x, z }. skip(x, z) leaves a gap, height(x, z) is the ground.
-- how: look (curb), high (1), wide (1.5), long = { 2.6, 4 }, lift (studs of the stone over the ground, 0.7)
function Ways.row(pen: any, points: { { number } }, how: any, height: (number, number) -> number?, skip: (number, number) -> boolean)
	local random = pen.random
	local way = Shape.way(points)
	local high, wide, lift = how.high or 1.2, how.wide or 1.5, how.lift or 0.75
	local span = how.long or { 2.6, 4.2 }
	local s = 0
	while s < way.long - 0.8 do
		local long = random:number(span[1], span[2])
		if way.long - s - long < span[1] * 0.6 then
			long = way.long - s
		end
		local x, z, turn = way:at(s + long / 2)
		local y = if skip(x, z) or (how.gaps and random:chance(how.gaps)) then nil else height(x, z)
		if y then
			local bx, bz = way:at(s)
			local fx, fz = way:at(s + long)
			local climb = math.deg(math.atan2((height(bx, bz) or y) - (height(fx, fz) or y), long))
			local extra = { ry = turn + 90 + random:number(-3.5, 3.5), rz = (if abs(climb) < 25 then climb else 0) + random:number(-1.6, 1.6), name = "Kerb" }
			local size = { long * 0.97, high * random:number(0.9, 1.15), wide * random:number(0.9, 1.1) }
			if how.plain then
				pen:bar(long + 0.02, high, wide, x, y + lift - high / 2, z, how.look or "curb", { ry = turn + 90, name = "Kerb" })
			else
				pen:form("stone", size[1], size[2], size[3], x, y + lift - size[2] / 2, z, (how.look or "curb") .. "~", extra)
			end
		end
		s += long
	end
end

-- Kerbs for all ways and round squares. Runs once, after the last way.
function Ways.borders(w: any)
	local how = w.style.path and w.style.path.kerb
	if how == false or how == nil then
		return
	end
	local model = Instance.new("Model")
	model.Name = "Kerbs"
	local pen = Pen.new(model, CFrame.new(0, 0, 0), w.style, w.row:fork("kerbs", 0, 0, #w.ways))
	local function onWay(x: number, z: number, but: any, more: number, laid: boolean?): boolean
		for _, one in w.ways do
			if one ~= but and not (laid and one.kind == "paving") and (one.way:distance(x, z)) < one.width / 2 + more then
				return true
			end
		end
		return false
	end
	local function onDeck(x: number, z: number, but: any): boolean
		for _, deck in w.decks do
			if deck == but or (not deck.round and not deck.strip and math.min(deck.hw, deck.hd) > 50) then -- the lawn itself
				continue
			end
			local inside = if deck.strip then (deck.strip:distance(x, z)) < deck.half + 0.4
				elseif deck.round then (x - deck.x) ^ 2 + (z - deck.z) ^ 2 < (deck.hw + 0.4) ^ 2
				else Shape.toRect(x, z, deck.x, deck.z, deck.hw, deck.hd, deck.turn) < 0.4
			if inside then
				return true
			end
		end
		return false
	end
	local function inThing(x: number, z: number): boolean -- the foot of a house, a gate, a bridge
		for _, item in w.items do
			local b = item.box
			if (item.folder == "Buildings" or item.id == "bridge") and b and math.abs(item.x - x) < 60 and math.abs(item.z - z) < 60 then
				local p = item.frame:Inverse() * (CFrame.new(x, item.frame.Position.Y, z)).Position
				if p.X > b[1] - 0.6 and p.X < b[2] + 0.6 and p.Z > b[5] - 0.6 and p.Z < b[6] + 0.6 then
					return true
				end
			end
		end
		return false
	end
	local water = if w.ground then w.ground.water else nil
	if w.floors then
		for _, line in Paving.outline(w, 0.72) do
			Ways.row(pen, line, how, function(x: number, z: number): number?
				local y = if w.ground then w.ground:height(x, z) else (w:deck(x, z) or 0) + 0.34
				return if not water or y > water + 0.4 then y else nil
			end, function(x: number, z: number): boolean
				return onWay(x, z, nil, 0.3, true) or onDeck(x, z, nil) or inThing(x, z)
			end)
		end
	end
	for _, one in w.ways do
		if one.kerb then
			for _, side in { -1, 1 } do
				Ways.row(pen, beside(one.points, side * (one.width / 2 + (how.out or 0.4))), how, function(x: number, z: number): number?
					local y = one.y or w:height(x, z)
					return if y and (not water or y > water + 0.4) then y else nil
				end, function(x: number, z: number): boolean
					return onWay(x, z, one, 0.3) or onDeck(x, z, nil) or inThing(x, z)
				end)
			end
		end
	end
	for _, deck in w.decks do
		if deck.round and not deck.under and not deck.rim and deck.hw > 8 then
			local ring = {}
			for i = 0, 64 do
				local a = i * math.pi / 32
				ring[i + 1] = { deck.x + math.sin(a) * (deck.hw + 0.5), deck.z + math.cos(a) * (deck.hw + 0.5) }
			end
			Ways.row(pen, ring, how, function(): number?
				return deck.y - 0.1
			end, function(x: number, z: number): boolean
				return onWay(x, z, nil, 0.3) or onDeck(x, z, deck) or inThing(x, z)
			end)
		end
	end
	if #model:GetChildren() > 0 then
		model.Parent = w.folders.Paths
	end
end

return Ways

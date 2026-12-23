--!strict
-- @part world/World | makes a whole place from a few lines: ground, pieces, ways, light, marks, and checks it | needs world/base, world/pieces, world/plans
--
-- Run by Lune in the project folder:  lune run world/make      writes gen/World.rbxm, gen/Terrain.rbxm, gen/light.json
--
--   local World = require("./kit/World")
--   local w = World.new({ style = "island", seed = 7 })
--   w:land{ size = { 420, 420 }, water = 0, shapes = { { "hills", high = 5 }, { "island", r = 150 } } }
--   w:path({ { 0, 120 }, { 4, 60 }, { -10, 10 } }, { width = 12 })
--   w:put("house", { x = 30, z = 10, face = { 0, 40 } })
--   w:put("lighthouse", { x = -70, z = -60, landmark = true })
--   w:scatter("tree", { count = 40 })
--   w:spawn{ x = 0, z = 112, turn = 180 }
--   w:view(1, "What a new player sees first", { 0, 14, 126 }, { -10, 14, 0 })
--   w:mood("golden")
--   w:save()
--
-- Rules: x runs to the right, z towards the visitor, y up, in studs. A piece looks to +z when turn is 0.
-- Same seed, same world. Put the big things first: a house levels the ground around it.
-- World.pieces(), World.plans() and World.moods() list everything there is.
-- Trees, rocks, cars and kerbs are meshes that Roblox gives away, named by their number (data/meshes.json, mesh.luau): nothing is
-- uploaded. w:put("ID of a mesh", { ... }) takes one like every other piece. World.new({ finish = false }) makes all of it of parts.

local fs, serde, stdio = require("@lune/fs"), require("@lune/serde"), require("@lune/stdio")
local roblox: any = require("@lune/roblox")
local Random = require("./base/random")
local Pen = require("./base/pen")
local Shape = require("./base/shape")
local Land = require("./base/land")
local Plate = require("./base/plate")
local Ways = require("./base/ways")
local Paving = require("./base/paving") :: any
local Wet = require("./base/wet") :: any
local Facets = require("./base/facets") :: any
local Mood = require("./base/mood")
local Style = require("./base/style")
local Check = require("./check")
local Mesh = require("./mesh") :: any

local Instance, CFrame, Vector3, Color3, Enum = roblox.Instance :: any, roblox.CFrame :: any, roblox.Vector3 :: any, roblox.Color3 :: any, roblox.Enum :: any

local World = {}
World.__index = World

export type World = any

local rad, sqrt, abs, max, min, floor = math.rad, math.sqrt, math.abs, math.max, math.min, math.floor
local FOLDERS = { "Ground", "Paths", "Buildings", "Plants", "Props", "Lights", "Marks" }

-- ------------------------------------------------------------------------------------------ files of the kit

-- The folder this file lies in, as Lune knows it.
local HERE = string.gsub(string.gsub(debug.info(1, "s"), '^%[string "(.-)"%]$', "%1"), "[/\\][^/\\]*$", "")

local function readJson(what: string, places: { string }): any
	for _, place in places do
		if fs.isFile(place) then
			local ok, value = pcall(serde.decode, "json", fs.readFile(place))
			if not ok then
				error(`{place} is not valid JSON: {value}`, 0)
			end
			return value
		end
	end
	error(`{what} was not found. Looked at: {table.concat(places, ", ")}`, 0)
end

local moods: any
local function allMoods(): any
	moods = moods or readJson("The list of moods", { HERE .. "/moods.json", HERE .. "/../data/moods.json", HERE .. "/../../data/moods.json" })
	return moods.moods
end

local function findStyle(id: string?): any
	local places = {}
	if not id or fs.isFile(HERE .. "/../style.json") then
		table.insert(places, HERE .. "/../style.json") -- a project has exactly one style
	end
	if id then
		table.insert(places, `{HERE}/../styles/{id}/world.json`)
		table.insert(places, `{HERE}/styles/{id}.json`)
	end
	local style = readJson(`The style "{id or "of the project"}"`, places)
	if id and style.id ~= id then
		-- the project has another style than the script asks for: the script wins when the kit has it
		local other = `{HERE}/../styles/{id}/world.json`
		if fs.isFile(other) then
			return serde.decode("json", fs.readFile(other))
		end
		error(`world/style.json is the style "{style.id}", but the script asks for "{id}". Use one of the two in both places.`, 0)
	end
	return style
end

local PIECES: { [string]: any } = {}
for _, group in {
	require("./pieces/houses"), require("./pieces/castle"), require("./pieces/plants"), require("./pieces/props"), require("./pieces/lamps"), require("./pieces/water"),
	require("./pieces/city"), require("./pieces/station"), require("./pieces/obby"), require("./pieces/people"), require("./pieces/far"),
	require("./pieces/show"), require("./pieces/timber"), require("./pieces/stronghold"), require("./pieces/market"), require("./pieces/shells"),
} :: { any } do
	for id, piece in group do
		if piece.hidden then
			continue -- a helper that other pieces use
		end
		if PIECES[id] then
			error(`two pieces are called "{id}"`, 0)
		end
		PIECES[id] = piece
	end
end
local PLANS: { [string]: any } = require("./plans/all") :: any

-- ------------------------------------------------------------------------------------------ the lists

local function listed(from: { [string]: any }): { any }
	local list = {}
	for id, item in from do
		if not item.hidden then
			table.insert(list, { id = id, say = item.say, options = item.options or {}, size = item.size, folder = item.folder })
		end
	end
	table.sort(list, function(a: any, b: any)
		return a.id < b.id
	end)
	return list
end

-- Every piece: id, one sentence, options, size { wide, high, deep }.
function World.pieces(): { any }
	return listed(PIECES)
end

-- Every ready arrangement (plaza, village, harbour ...) for w:compose.
function World.plans(): { any }
	return listed(PLANS)
end

function World.moods(): { any }
	local list = {}
	for id, mood in allMoods() do
		table.insert(list, { id = id, say = mood.say, use = mood.use, styles = mood.styles, inside = mood.inside })
	end
	table.sort(list, function(a: any, b: any)
		return a.id < b.id
	end)
	return list
end

-- ------------------------------------------------------------------------------------------ a new world

function World.new(spec: { style: string?, seed: number?, name: string?, finish: boolean? }): World
	local style = Style.read(findStyle(spec.style))
	style.forms = spec.finish ~= false
	local seed = spec.seed or 1
	local root = Instance.new("Folder")
	root.Name = "World"
	local folders = {}
	for _, name in FOLDERS do
		local folder = Instance.new("Folder")
		folder.Name = name
		folder.Parent = root
		folders[name] = folder
	end
	return setmetatable({
		style = style, seed = seed, root = root, folders = folders, items = {}, decks = {}, ways = {}, sights = {}, views = {}, eyed = {}, marks = {}, seen = {},
		row = Random.new(seed), random = Random.new(seed * 7919 + 13), made = os.clock(), notes = {}, finish = spec.finish ~= false,
	}, World)
end

-- Something the maker should know; printed by save, once per sentence.
function World.note(self: World, text: string)
	if not self.seen[text] then
		self.seen[text] = true
		table.insert(self.notes, text)
	end
end

-- ------------------------------------------------------------------------------------------ the ground

-- Terrain. See base/land.luau for the shapes. { size, water, base, height, shapes, sea, snow, beach }
-- facets = true: the same land as large plain triangles made of parts (base/facets.luau), for land without water and caves.
function World.land(self: World, spec: any): World
	self.ground = Land.new(spec, self.style.terrain, self.seed)
	if spec.facets and (spec.water or #self.ground.caves > 0) then
		error("Land of facets has no water and no caves. Leave facets away, then it becomes terrain.", 0)
	end
	self.ground.facets = spec.facets == true
	self.ground.wood = spec.wood
	self.ground.sunk = function(x: number, z: number): number
		return if self.floors then Paving.drop(self, x, z) else 0
	end
	return self
end

-- A flat piece of ground made of parts. See base/plate.luau: { size, x, z, y, turn, pattern, tile, looks, under, rim }
function World.plate(self: World, spec: any?): World
	Plate.make(self, spec or {})
	return self
end

-- A paved square, melted into all other paving: { x, z, w, d, turn, round } or { x, z, r }. See base/paving.luau.
function World.pave(self: World, spec: any): World
	Paving.add(self, spec)
	return self
end

-- Ground after rain, with the shine of shops and signs in it: { x, z, w, d, turn, y }. See base/wet.luau.
function World.wet(self: World, spec: any): World
	Wet.make(self, spec)
	return self
end

-- Does somebody stand on paving here?
function World.paved_at(self: World, x: number, z: number): boolean
	return self.floors ~= nil and Paving.edge(self, x, z) < 0.6
end

-- The height people walk on: paving lies a hand over a plate, and the lawn beside it a little lower.
local function lie(self: World, x: number, z: number): number?
	local ground = self.ground
	if self:paved_at(x, z) then
		return if ground then ground:height(x, z) else (self:deck(x, z) or 0) + 0.34
	end
	if not ground then
		return nil
	end
	return (if self.lawn then self.lawn(x, z) else nil) or ground:height(x, z) - ground.sunk(x, z)
end

-- The height of the ground at a place: terrain, paving, the highest plate, a dock, a bridge, a sidewalk; nil over nothing.
function World.height(self: World, x: number, z: number): number?
	local ground = lie(self, x, z)
	local deck = self:deck(x, z)
	return if ground and deck then max(ground, deck) else ground or deck
end

-- The highest plate, dock, bridge, floor or sidewalk at a place; nil where there is only terrain or nothing.
function World.deck(self: World, x: number, z: number): number?
	local best: number? = nil
	for _, deck in self.decks do
		local y: number? = nil
		if deck.strip then
			local d, along = deck.strip:distance(x, z)
			if d < deck.half then
				y = deck.y
				if deck.rise then -- a bridge: heights along it
					local at = along / deck.strip.long * (#deck.rise - 1)
					local i = min(floor(at), #deck.rise - 2)
					y = deck.rise[i + 1] + (deck.rise[i + 2] - deck.rise[i + 1]) * (at - i)
				end
			end
		else
			local dx, dz = x - deck.x, z - deck.z
			if dx * dx + dz * dz < deck.far and (if deck.round then true else Shape.toRect(x, z, deck.x, deck.z, deck.hw, deck.hd, deck.turn) < 0) then
				y = deck.y
			end
		end
		if y and (not best or y > best) then
			best = y
		end
	end
	return best
end

function World.slope(self: World, x: number, z: number): number
	local a, b, c, d = self:height(x + 2, z), self:height(x - 2, z), self:height(x, z + 2), self:height(x, z - 2)
	if not (a and b and c and d) then
		return 9
	end
	return sqrt((a - b) ^ 2 + (c - d) ^ 2) / 4
end

-- Another material on terrain: { material = "Mud", x, z, r } or { material, points, wide } or { material, x, z, w, d, turn }
function World.paint(self: World, spec: any): World
	if self.ground then
		self.ground:paint(spec)
	end
	return self
end

-- Levels the terrain for something of your own: { x, z, w, d, turn, level, soft }. Gives the height.
function World.level(self: World, spec: any): number
	if not self.ground then
		return self:height(spec.x, spec.z) or 0
	end
	return self.ground:pad(spec.x, spec.z, (spec.w or 20) / 2, (spec.d or spec.w or 20) / 2, spec.turn, spec.level, spec.soft)
end

-- ------------------------------------------------------------------------------------------ pieces

-- What the finish of a style puts in the place of a piece: only meshes that can stand in a place today, else nil.
local function finished(self: World, id: string): any
	local own = self.finish and self.style.finish and self.style.finish[id]
	if not own then
		return nil
	end
	local list = {}
	for _, one in if type(own) == "table" and #own > 0 then own else { own } do
		local name = if type(one) == "table" then one.is else one
		if PIECES[name] or Mesh.usable(name) then
			table.insert(list, one)
		end
	end
	return if #list > 0 then list else nil
end

local function resolve(self: World, id: string, random: any): (string, any, any)
	local options: any = {}
	local at, depth = id, 0
	while true do
		local own = finished(self, at) or self.style.pieces[at]
		if own == nil or depth > 4 then
			break
		end
		-- "cottage" or { "round", "palm" } (one of them) or { is = "cottage", roof = "thatch" }
		if type(own) == "table" and #own > 0 then
			own = own[random:whole(1, #own)]
		end
		if type(own) == "table" then
			for key, value in own do
				if key ~= "is" and options[key] == nil then
					options[key] = value
				end
			end
			own = own.is or at
		end
		if own == at then
			break
		end
		at = own
		depth += 1
	end
	local piece = PIECES[at] or Mesh.piece(at)
	if not piece then
		local near = {}
		for name in PIECES do
			if string.sub(name, 1, 2) == string.sub(id, 1, 2) or string.find(name, id, 1, true) or string.find(id, name, 1, true) then
				table.insert(near, name)
			end
		end
		table.sort(near)
		error(`There is no piece "{id}".` .. (if #near > 0 then ` Did you mean: {table.concat(near, ", ")}?` else " World.pieces() lists all of them."), 0)
	end
	return at, piece, options
end

local ALLOWED = { base = true, x = true, y = true, z = true, turn = true, face = true, scale = true, name = true, seed = true, landmark = true, tag = true, set = true, sink = true, level = true, pass = true, points = true, to = true, from = true, look = true, looks = true, folder = true, lift = true, text = true, font = true }

-- What people say about any house, tree or stall. When the piece of this style cannot do it, nobody has to hear about it.
local GENERAL = { inside = true, text = true, floors = true, tall = true, goods = true, roof = true, door = true, chimney = true, light = true, high = true, leaf = true, porch = true }

-- The box a model fills, seen from its own place: x0, x1, y0, y1, z0, z1
local function extent(model: any, frame: any): { number }
	local back = frame:Inverse()
	local x0: number, x1: number, y0: number, y1: number, z0: number, z1: number = math.huge, -math.huge, math.huge, -math.huge, math.huge, -math.huge
	for _, part in model:GetDescendants() do
		if part:IsA("BasePart") and part.Transparency < 0.89 then -- rays of light take no room
			local cf, size = back * part.CFrame, part.Size
			local x, y, z, a, b, c, d, e, f, g, h, i = cf:GetComponents()
			local sx, sy, sz = size.X / 2, size.Y / 2, size.Z / 2
			local ex, ey, ez = abs(a) * sx + abs(b) * sy + abs(c) * sz, abs(d) * sx + abs(e) * sy + abs(f) * sz, abs(g) * sx + abs(h) * sy + abs(i) * sz
			x0, x1, y0, y1, z0, z1 = min(x0, x - ex), max(x1, x + ex), min(y0, y - ey), max(y1, y + ey), min(z0, z - ez), max(z1, z + ez)
		end
	end
	return { x0, x1, y0, y1, z0, z1 } :: any
end

-- Puts a piece into the world and gives its Model.
--   w:put("house", { x = 27, z = -12, turn = -16 })
-- Everywhere possible: x, z, y (else the ground), turn or face = { x, z }, scale, name, seed, looks = { wall = "brick" },
-- landmark = true, tag = "Shop", set = { Id = "bait" }, sink (studs into the ground). The other options belong to the piece.
function World.put(self: World, id: string, o: any): any
	local opts = o or {}
	local x, z = opts.x or (opts.from and opts.from[1]) or (opts.points and opts.points[1][1]) or 0, opts.z or (opts.from and opts.from[2]) or (opts.points and opts.points[1][2]) or 0
	local random = self.row:fork(id, x, z, opts.seed or 0)
	local real, piece, own = resolve(self, id, random)
	local given = table.clone(own)
	for key, value in opts do
		if not ALLOWED[key] and not (piece.options and piece.options[key]) and own[key] == nil and not piece.mesh and not (id ~= real and GENERAL[key]) then
			local names = {}
			for name in piece.options or {} do
				table.insert(names, name)
			end
			table.sort(names)
			self:note(`"{real}" has no option "{key}" and ignores it. It has: {if #names > 0 then table.concat(names, ", ") else "none"}.`)
		end
		given[key] = value
	end

	local turn = given.turn
	if given.face then
		turn = Shape.facing(x, z, given.face[1] or given.face.x, given.face[2] or given.face.z)
	elseif not turn then
		turn = (given.base or 0) + (if piece.free then random:number(0, 360) elseif piece.lazy then random:number(-piece.lazy, piece.lazy) else 0)
	end
	if own.scale and opts.scale then
		given.scale = own.scale * opts.scale -- the mesh stands in for a piece of another size
	end
	local scale = given.scale or (if piece.vary then random:about(piece.vary) else 1)

	-- the ground: a house wants it level, everything else stands on what is there
	local line = piece.line and (given.points ~= nil or given.to ~= nil)
	local own_floor = piece.floor -- rooms bring their own floor and may stand over nothing
	local auto = given.y == nil and not piece.air
	local y = given.y or 0
	local rise = 0 -- studs its top or floor lies over the ground when the ground decides the height
	if auto then
		rise = if type(piece.rise) == "function" then (piece.rise :: any)(given) else piece.rise or 0
		local size = if type(piece.size) == "function" then (piece.size :: any)(given, self.style) else piece.size
		-- houses level the ground; so do carts, tables and stalls when it falls away under them
		local flat = piece.flat
		if not flat and self.ground and piece.folder ~= "Plants" and piece.folder ~= "Paths" and piece.folder ~= "Marks" and max(size[1], size[3]) >= 5 and self:slope(x, z) > 0.05 then
			flat = 7
		end
		if flat and self.ground and not line and not self:deck(x, z) and not (self.floors and Paving.edge(self, x, z) < -3) then
			y = self.ground:pad(x, z, size[1] / 2 * scale + 1, size[3] / 2 * scale + 1, turn, given.level, flat)
		else
			local ground = self:height(x, z)
			if not ground and not own_floor then
				self:note(`"{id}" at {x}, {z} has no ground under it and stands at height 0. Give y, or a plate there.`)
			end
			y = ground or 0
		end
		y += rise - (given.sink or (if self.ground then piece.sink or 0 else 0)) * scale
	end
	y += given.lift or 0

	local model = Instance.new("Model")
	model.Name = given.name or piece.name or (string.gsub(string.gsub(real, "%-", " "), "^%l", string.upper))
	local frame = if line then CFrame.new(0, 0, 0) else CFrame.new(x, y, z) * CFrame.Angles(0, rad(turn), 0)
	local pen = Pen.new(model, frame, self.style, random)
	pen.k = if line then 1 else scale
	if given.looks then
		pen = pen:dressed(given.looks)
	end
	piece.make(pen, given, self)
	model.Parent = self.folders[given.folder or piece.folder or "Props"]
	if pen.tally.shine then
		self.shines = self.shines or {}
		table.move(pen.tally.shine, 1, #pen.tally.shine, #self.shines + 1, self.shines)
	end
	if given.landmark then
		model:AddTag("Landmark")
	end
	if given.tag then
		model:AddTag(given.tag)
	end
	for key, value in given.set or {} do
		model:SetAttribute(key, value)
	end

	local box = extent(model, frame)
	local item = {
		id = real, asked = id, model = model, x = x, y = y, z = z, turn = turn, scale = scale, auto = auto and not line and not own_floor, box = box, folder = piece.folder or "Props",
		landmark = given.landmark, high = box[4] - box[3], parts = pen.tally.parts, plant = piece.folder == "Plants", stem = piece.stem, line = line, room = own_floor, given = given.y ~= nil, hangs = piece.air or piece.pass or piece.rise ~= nil or piece.folder == "Lights" or piece.folder == "Marks" or piece.folder == "Ground", air = piece.air or given.y ~= nil,
		raised = (given.lift or 0) + (if piece.raised then piece.raised(given) else 0), -- it shall stand in the air: a runner, somebody on a stool
		frame = frame, sink = (given.sink or (if self.ground then piece.sink or 0 else 0)) * scale - (given.lift or 0) - rise, pass = piece.pass, points = if line then given.points or { given.from or { x, z }, given.to } else nil,
	}
	table.insert(self.items, item)
	if given.landmark then
		self.landmark = item
	end
	return model
end

-- Is this place free of pieces, ways and wanted views? Tall things also keep out of the lines of sight.
function World.free(self: World, x: number, z: number, margin: number?, tall: boolean?): boolean
	local room = margin or 2
	for _, item in self.items do
		if not item.air then
			if item.points then
				for i = 1, #item.points - 1 do
					local way = item.way
					if not way then
						way = Shape.way(item.points)
						item.way = way
					end
					if way:distance(x, z) < room + 1.5 then
						return false
					end
				end
			elseif item.stem then -- a tree takes only its trunk
				if (x - item.x) ^ 2 + (z - item.z) ^ 2 < (room + item.stem * item.scale) ^ 2 then
					return false
				end
			else
				local b = item.box
				local cx, cz = (b[1] + b[2]) / 2, (b[5] + b[6]) / 2
				local a = rad(item.turn)
				local wx, wz = item.x + cx * math.cos(a) + cz * math.sin(a), item.z - cx * math.sin(a) + cz * math.cos(a)
				if Shape.toRect(x, z, wx, wz, (b[2] - b[1]) / 2, (b[6] - b[5]) / 2, item.turn) < room then
					return false
				end
			end
		end
	end
	if tall then
		for _, sight in self.sights do
			local way = sight.way
			local d, along = way:distance(x, z)
			if d < sight.wide / 2 and along > 0 and along < way.long then
				return false
			end
		end
	end
	return true
end

-- Many pieces with a natural spread:
--   w:scatter("tree", { count = 40, gap = 12 })       w:scatter({ "bush", "rock", "bush" }, { count = 60, x = 0, z = 0, r = 90, groups = 12 })
-- area: x, z, r (a circle), or x, z, w, d (a rectangle), or nothing (all land); hole = r of a free middle; within = function(x: any, z: any) -> boolean.
-- groups: things stand in that many clusters. gap: studs between two of them. ways: studs to the edge of a path (3).
-- slope: the steepest ground (0.55). low, high: heights above the water or ground 0. with: options for every piece.
function World.scatter(self: World, ids: string | { string }, o: any?): number
	local opts = o or {}
	local list = if type(ids) == "table" then ids else { ids }
	local count, gap = opts.count or 20, opts.gap or 7
	local random = self.row:fork("scatter", table.concat(list, "+"), opts.x or 0, opts.z or 0, count, opts.seed or 0)
	local size = if self.ground then self.ground.size else self:reach()
	local cx, cz, w, d, r = opts.x or 0, opts.z or 0, opts.w or size[1], opts.d or opts.w or size[2], opts.r
	local water = self.ground and self.ground.water
	local low, high = opts.low or (if water then water + 1.2 else -math.huge), opts.high or math.huge
	local steep, ways = opts.slope or 0.55, opts.ways or 3
	local groups = opts.groups
	local middles = {}
	local placed = {}
	local grid: { [string]: { { number } } } = {}
	local cell = max(gap, 1)
	local function near(x: number, z: number): boolean
		local gx, gz = floor(x / cell), floor(z / cell)
		for i = gx - 1, gx + 1 do
			for k = gz - 1, gz + 1 do
				for _, p in grid[i .. ":" .. k] or {} do
					if (p[1] - x) ^ 2 + (p[2] - z) ^ 2 < gap * gap then
						return true
					end
				end
			end
		end
		return false
	end
	local function good(x: number, z: number): boolean
		if r and (x - cx) ^ 2 + (z - cz) ^ 2 > r * r then
			return false
		end
		if opts.hole and (x - cx) ^ 2 + (z - cz) ^ 2 < opts.hole * opts.hole then
			return false
		end
		if opts.within ~= nil and not opts.within(x, z) then
			return false
		end
		if near(x, z) then
			return false
		end
		for _, way in self.ways do
			if way.way:distance(x, z) < way.width / 2 + ways then
				return false
			end
		end
		local h = self:height(x, z)
		if not h or h < low or h > high or self:slope(x, z) > steep then
			return false
		end
		return self:free(x, z, opts.room or 2, opts.tall ~= false and (PIECES[list[1]] == nil or PIECES[list[1]].stem ~= nil))
	end
	local function anywhere(): (number, number)
		if r then
			local a, s = random:number(0, 2 * math.pi), sqrt(random:number()) * r
			return cx + math.cos(a) * s, cz + math.sin(a) * s
		end
		return cx + random:number(-w / 2, w / 2), cz + random:number(-d / 2, d / 2)
	end
	local tries = count * (opts.tries or 30)
	while #placed < count and tries > 0 do
		tries -= 1
		local x, z
		if groups then
			if #middles < groups then
				x, z = anywhere()
				if good(x, z) then
					table.insert(middles, { x, z })
				end
			end
			if #middles == 0 then
				continue
			end
			local m = middles[random:whole(1, #middles)]
			-- dense in the middle of a cluster, thin at its edge
			local a, s = random:number(0, 2 * math.pi), (random:number() ^ 1.3) * (opts.spread or gap * 3.2)
			x, z = m[1] + math.cos(a) * s, m[2] + math.sin(a) * s
		else
			x, z = anywhere()
		end
		if good(x, z) then
			local id = list[random:whole(1, #list)]
			local with = if opts.with then table.clone(opts.with) else {}
			with.x, with.z = x, z
			self:put(id, with)
			table.insert(placed, { x, z })
			local key = floor(x / cell) .. ":" .. floor(z / cell)
			grid[key] = grid[key] or {}
			table.insert(grid[key], { x, z })
		end
	end
	if #placed < count * 0.6 then
		self:note(`Of {count} x {table.concat(list, "/")} only {#placed} found a free place. Give a larger area, a smaller gap or fewer pieces.`)
	end
	return #placed
end

-- The size of everything put so far, when there is no terrain: { wide, deep }
function World.reach(self: World): { number }
	local x, z = 40, 40
	for _, deck in self.decks do
		if deck.x then
			x, z = max(x, abs(deck.x) + deck.hw), max(z, abs(deck.z) + (deck.hd or deck.hw))
		end
	end
	return { x * 2, z * 2 }
end

-- ------------------------------------------------------------------------------------------ ways, views, marks

-- A way through { x, z } points: { width = 12, kind = "ground" | "slabs" | "planks" | "stones" | "road" | "strip", round = true }
function World.path(self: World, points: { { number } }, o: any?): World
	Ways.make(self, points, o or {})
	return self
end

-- Keeps the line between two places free of trees: from the spawn to the landmark.
function World.sight(self: World, from: { number }, to: { number }, wide: number?): World
	table.insert(self.sights, { way = Shape.way({ { from[1], from[#from] }, { to[1], to[#to] } }), wide = wide or 24, from = from, to = to })
	return self
end

local function unseen(self: World, name: string, size: { number }, cf: any): any
	local part = Instance.new("Part")
	part.Name = name
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.CastShadow = false
	part.Transparency = 1
	part.Size = Vector3.new(size[1], size[2], size[3])
	part.CFrame = cf
	part.Parent = self.folders.Marks
	return part
end

-- Where players start. turn: the direction they look, 0 is +z like every piece. More than one spawn is fine.
function World.spawn(self: World, o: any): any
	local y = o.y or self:height(o.x, o.z) or 0
	local turn = if o.face then Shape.facing(o.x, o.z, o.face[1], o.face[2]) else o.turn or 0
	local pad = Instance.new("SpawnLocation")
	pad.Name = o.name or "Start"
	pad.Anchored = true
	pad.Size = Vector3.new(o.w or 10, 1, o.d or 10)
	pad.CFrame = CFrame.new(o.x, y - 0.45, o.z) * CFrame.Angles(0, rad(turn + 180), 0)
	pad.Transparency = 1
	pad.CanCollide = false
	pad.CanQuery = false
	pad.CastShadow = false
	pad.Neutral = true
	pad.Duration = 0
	pad.TopSurface = Enum.SurfaceType.Smooth
	pad.BottomSurface = Enum.SurfaceType.Smooth
	pad:AddTag("Spawn")
	pad.Parent = self.folders.Marks
	self.start = self.start or { x = o.x, y = y, z = o.z, turn = turn }
	return pad
end

-- An invisible place with a meaning for the game: w:mark("Zone", { x = 0, z = 0, w = 40, h = 20, d = 40, Name = "Market" })
-- Names with a capital become attributes. Marks that players must see (Coin, Checkpoint, Bounce, Goal, Mover, Conveyor)
-- are drawn as the piece of that name.
local BODY = { Coin = "coin", Checkpoint = "checkpoint", Bounce = "bounce", Goal = "finish", Mover = "mover", Conveyor = "conveyor", Kill = "lava" }
function World.mark(self: World, tag: string, o: any): any
	local values, place = {}, {}
	for key, value in o do
		local first = string.byte(key, 1)
		if first >= 65 and first <= 90 then
			values[key] = value
		else
			place[key] = value
		end
	end
	local item
	if BODY[tag] and place.see ~= false then
		place.see = nil
		place.set = nil
		place.folder = "Marks"
		local model = self:put(BODY[tag], place)
		item = model:FindFirstChild("Touch", true) or model
		if not item:HasTag(tag) then
			item:AddTag(tag)
		end
		if item:IsA("BasePart") then
			item.CanTouch = true
		end
	else
		local w, h, d = place.w or 4, place.h or 4, place.d or place.w or 4
		local y = place.y or ((self:height(place.x, place.z) or 0) + (if place.h then place.h / 2 else 3))
		local turn = if place.face then Shape.facing(place.x, place.z, place.face[1], place.face[2]) else place.turn or 0
		item = unseen(self, tag, { w, h, d }, CFrame.new(place.x, y, place.z) * CFrame.Angles(0, rad(turn + 180), 0))
		item:AddTag(tag)
		item.CanTouch = tag == "Zone" or tag == "Kill"
	end
	for key, value in values do
		item:SetAttribute(key, value)
	end
	table.insert(self.marks, { tag = tag, x = o.x, z = o.z, item = item, values = values })
	return item
end

-- A camera for `rbx look`: view 1 is what a new player sees first. eye and goal are { x, y, z }.
function World.view(self: World, order: number, text: string, eye: { number }, goal: { number }, fov: number?): any
	local item = unseen(self, "View", { 1, 1, 1 }, CFrame.lookAt(Vector3.new(eye[1], eye[2], eye[3]), Vector3.new(goal[1], goal[2], goal[3])))
	item:AddTag("View")
	item:SetAttribute("Order", order)
	item:SetAttribute("Text", text)
	if fov then
		item:SetAttribute("Fov", fov)
	end
	table.insert(self.views, { order = order, text = text, eye = eye, goal = goal })
	return item
end

-- A camera behind the shoulder of a player who stands at x, z and looks at a place: the honest picture. It looks a little down
-- (7 to 20 degrees), so that the ground takes the larger half, and the player stands beside the middle, not in front of the goal.
local EYE, ASIDE = 10.5, 4
function World.lowered(_self: World, eye: { number }, goal: { number }): { number }
	local flat = max(1, sqrt((goal[1] - eye[1]) ^ 2 + (goal[3] - eye[3]) ^ 2))
	return { goal[1], eye[2] + math.clamp(goal[2] - eye[2], -flat * 0.36, -flat * 0.125), goal[3] }
end
function World.eyes(self: World, order: number, text: string, x: number, z: number, goal: { number }, back: number?): any
	local ground = self:height(x, z) or 0
	local dx, dz = goal[1] - x, goal[#goal] - z
	local long = max(1, sqrt(dx * dx + dz * dz))
	local away = back or 15
	local eye = { x - dx / long * away + dz / long * ASIDE, ground + EYE, z - dz / long * away - dx / long * ASIDE }
	local look = self:lowered(eye, if #goal == 3 then goal else { goal[1], (self:height(goal[1], goal[2]) or 0) + 8, goal[2] })
	local item = self:view(order, text, eye, look)
	item:SetAttribute("Stands", Vector3.new(x, ground, z)) -- rbx look draws a player there
	table.insert(self.eyed, { item = item, view = self.views[#self.views], x = x, z = z, goal = look, back = away })
	return item
end

-- The camera of a player slides forward when something is behind him. So do these: once everything stands, each looks for
-- the nearest place without a wall, a tree or a roof in front of the lens.
local function clearViews(self: World)
	if #self.eyed == 0 then
		return
	end
	local facts = Check.collect(self)
	for _, one in self.eyed do
		local goal = one.goal
		local dx, dz = goal[1] - one.x, goal[3] - one.z
		local long = max(1, sqrt(dx * dx + dz * dz))
		dx, dz = dx / long, dz / long
		local near = {}
		for _, f in facts do
			if (f.x - one.x) ^ 2 + (f.z - one.z) ^ 2 < (f.r + 46) ^ 2 then
				table.insert(near, f)
			end
		end
		local best, bestEye = math.huge, nil
		for i, try in { { 1, 0, 0 }, { 0.75, 0, 0 }, { 1, 4, 0 }, { 1, 8, 0 }, { 0.6, 4, -1 }, { 0.6, 1, -1 }, { 0.75, 7, 0 }, { 0.75, -7, 0 }, { 1.3, 0, 2 }, { 0.3, 9, 0 }, { 0.3, -9, 0 }, { 0.1, 0, -2 }, { 1, 12, 2 }, { 1, -12, 2 } } do
			local back = one.back * try[1]
			local side = ASIDE - try[2]
			local ex, ez = one.x - dx * back + dz * side, one.z - dz * back - dx * side
			local ground = self:height(ex, ez) or self:height(one.x, one.z) or 0
			local eye = { ex, max(ground + 4, (self:height(one.x, one.z) or 0) + EYE + try[3]), ez }
			goal = self:lowered(eye, one.goal)
			local cost = i * 0.12
			-- a camera behind a wall sees the outside of the house: the player himself must be in sight
			if Check.blocked(self, near, { one.x, (self:height(one.x, one.z) or 0) + 4.6, one.z }, eye, nil, true) then
				cost += 25
			end
			-- how much of the picture do near things fill? Things at its edge are welcome: they frame it.
			local gx, gy, gz = goal[1] - eye[1], goal[2] - eye[2], goal[3] - eye[3]
			local gl = max(1, sqrt(gx * gx + gy * gy + gz * gz))
			for _, f in near do
				if f.seen and f.clear < 0.8 and f.folder ~= "Ground" and f.folder ~= "Paths" then
					if Check.inside(f, eye[1], eye[2], eye[3], 1.2) then
						cost += 30
					end
					local vx, vy, vz = f.x - eye[1], f.y - eye[2], f.z - eye[3]
					local far = sqrt(vx * vx + vy * vy + vz * vz)
					if far < 24 and far > 0.5 then
						local angle = math.acos(math.clamp((vx * gx + vy * gy + vz * gz) / far / gl, -1, 1))
						local size = f.r / far
						if angle < 0.5 + size then
							cost += min(1, size * size * 2) * (if angle < 0.3 then 2.4 else 0.7) * (1.1 - far / 24)
						end
					end
				end
			end
			for _, ray in { { 0, 0, 3 }, { -7, 0, 1.6 }, { 7, 0, 1.6 }, { -20, 0, 1.2 }, { 20, 0, 1.2 }, { -36, 2, 0.7 }, { 36, 2, 0.7 }, { 0, 14, 1 }, { 0, -14, 0.6 } } do
				local a = rad(ray[1])
				local rx, rz = dx * math.cos(a) + dz * math.sin(a), dz * math.cos(a) - dx * math.sin(a)
				local tilt = (goal[2] - eye[2]) / long + math.tan(rad(ray[2]))
				local hit = Check.blocked(self, near, eye, { eye[1] + rx * 19, eye[2] + tilt * 19, eye[3] + rz * 19 }, nil, true)
				if hit then
					cost += ray[3]
				end
			end
			if cost < best then
				best, bestEye = cost, eye
			end
		end
		if bestEye then
			goal = self:lowered(bestEye, one.goal)
			one.item.CFrame = CFrame.lookAt(Vector3.new(bestEye[1], bestEye[2], bestEye[3]), Vector3.new(goal[1], goal[2], goal[3]))
			one.view.eye = bestEye
		end
	end
end

-- ------------------------------------------------------------------------------------------ plans, light, saving

-- A ready arrangement of pieces: w:compose("village", { x = 0, z = -40 }). It gives a table with the places it used.
function World.compose(self: World, id: string, o: any?): any
	local plan = PLANS[id]
	if not plan then
		local names = {}
		for name in PLANS do
			table.insert(names, name)
		end
		table.sort(names)
		error(`There is no plan "{id}". There are: {table.concat(names, ", ")}`, 0)
	end
	local opts = table.clone(o or {})
	opts.x, opts.z, opts.turn = opts.x or 0, opts.z or 0, opts.turn or 0
	return plan.make(self, opts)
end

-- The light: w:mood("golden") or w:mood("golden", { Lighting = { ClockTime = 17 } }) to change single values.
function World.mood(self: World, id: string, change: any?): World
	local all = allMoods()
	local mood = all[id]
	if not mood then
		local names = {}
		for name in all do
			table.insert(names, name)
		end
		table.sort(names)
		error(`There is no mood "{id}". There are: {table.concat(names, ", ")}`, 0)
	end
	self.light = Mood.merge(mood, change)
	self.lightId = id
	return self
end

-- Moves things that stand on ground which was levelled or crossed by a way after they were put.
local function settle(self: World)
	for _, item in self.items do
		if item.auto then
			local ground = self:height(item.x, item.z)
			if ground then
				local by = ground - item.sink - item.y
				if abs(by) > 0.03 then
					for _, part in item.model:GetDescendants() do
						if part:IsA("BasePart") then
							part.CFrame = CFrame.new(0, by, 0) * part.CFrame
						end
					end
					item.y += by
					item.frame = CFrame.new(0, by, 0) * item.frame
				end
			end
		end
	end
end

-- What can only be made when everything else stands: the lawn, the paving, the kerbs of all ways.
local function complete(self: World)
	local ground = self.ground
	if ground and ground.facets and not self.lawn then
		self.lawn = Facets.make(self, function(x: number, z: number): number
			return ground:height(x, z) - ground.sunk(x, z)
		end, function(x: number, z: number): number
			return Paving.edge(self, x, z)
		end)
	end
	settle(self)
	if not self.bordered then
		self.bordered = true
		Paving.lay(self, function(x: number, z: number): number
			return if ground then ground:height(x, z) else (self:deck(x, z) or 0) + 0.34
		end)
		Ways.borders(self)
		Wet.shine(self)
	end
end

-- Looks for the usual faults and gives rows { name, state = "ok" | "look" | "bad", say, where, do }. See check.luau.
function World.check(self: World, options: any?): { any }
	complete(self)
	return Check.run(self, options)
end

-- Writes gen/World.rbxm, gen/Terrain.rbxm, gen/light.json, gen/world-check.json and one line with counts.
-- { to = "gen", check = true, quiet = false }
function World.save(self: World, options: any?): any
	local o = options or {}
	local to = o.to or "gen"
	complete(self)
	clearViews(self)
	if not fs.isDir(to) then
		fs.writeDir(to)
	end
	for name, folder in self.folders do
		if #folder:GetChildren() == 0 and name ~= "Marks" then
			folder.Parent = self.root -- empty folders stay: the contract names them
		end
	end
	if #self.views == 0 then
		self:note("There is no view yet: w:view(1, \"What a new player sees first\", { x, y, z }, { x, y, z }) tells `rbx look` where to stand.")
	end
	if not self.start then
		self:note("There is no spawn yet: w:spawn{ x = 0, z = 0, turn = 180 }.")
	end
	local parts, lights = 0, 0
	for _, item in self.root:GetDescendants() do
		if item:IsA("BasePart") then
			parts += 1
		elseif item:IsA("Light") then
			lights += 1
		end
	end
	fs.writeFile(to .. "/World.rbxm", roblox.serializeModel({ self.root }))
	local cells = 0
	if not self.light then
		self:mood(self.style.moods[1])
	end
	local terrain = Instance.new("Terrain") -- always there, so that every project may name the file
	terrain.Name = "Terrain"
	if self.ground and not self.ground.facets then
		local blob, used = self.ground:encode()
		terrain.SmoothGrid = blob
		for _, amount in used do
			cells += amount
		end
		local g = self.style.terrain
		for name, hex in g.colors or {} do
			terrain:SetMaterialColor(Enum.Material[name], Color3.fromHex(hex))
		end
		local water = g.water or {}
		terrain.WaterColor = Color3.fromHex(water.color or "2C8FA8")
		terrain.WaterTransparency = water.transparency or 0.4
		terrain.WaterReflectance = water.reflectance or 0.6
		terrain.WaterWaveSize = water.waveSize or 0.12
		terrain.WaterWaveSpeed = water.waveSpeed or 8
		terrain.Decoration = g.grass ~= false
		terrain.GrassLength = g.grassLength or 0.35
	end
	if self.light.Clouds then -- clouds live inside the terrain, also where there is no ground
		local clouds = Instance.new("Clouds")
		clouds.Cover = self.light.Clouds.Cover or 0.5
		clouds.Density = self.light.Clouds.Density or 0.5
		local c = self.light.Clouds.Color or { 255, 255, 255 }
		clouds.Color = Color3.fromRGB(c[1], c[2], c[3])
		clouds.Parent = terrain
	end
	fs.writeFile(to .. "/Terrain.rbxm", roblox.serializeModel({ terrain }))
	fs.writeFile(to .. "/light.json", serde.encode("json", Mood.node(self.light, self.lightId), true))
	local rows = {}
	if o.check ~= false then
		rows = self:check()
		fs.writeFile(to .. "/world-check.json", serde.encode("json", { style = self.style.id, mood = self.lightId, parts = parts, lights = lights, cells = cells, rows = rows }, true))
	end
	if not o.quiet then
		local bad, look = 0, 0
		for _, row in rows do
			if row.state == "bad" then
				bad += 1
			elseif row.state == "look" then
				look += 1
			end
		end
		for _, text in self.notes do
			stdio.write("  note: " .. text .. "\n")
		end
		for _, row in rows do
			if row.state ~= "ok" then
				stdio.write(`  {row.state}: {row.say}{if row["do"] then " " .. row["do"] else ""}\n`)
			end
		end
		-- the last line is the short one: rbx make shows it
		stdio.write(string.format("world: %d parts in %d pieces, %d lamps, %d terrain cells, style %s, light %s, %.2f s", parts, #self.items, lights, cells, self.style.id, self.lightId, os.clock() - self.made))
		stdio.write(if o.check == false then "\n" elseif bad + look == 0 then "; checked, nothing to repair\n" else `; {bad} to repair, {look} to look at (gen/world-check.json)\n`)
	end
	return { parts = parts, lights = lights, cells = cells, rows = rows, notes = self.notes }
end

return World

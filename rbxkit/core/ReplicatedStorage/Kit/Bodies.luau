--!strict
-- @part bodies | draws the enemies of Crowd and Waves on the device: bodies are used again and glide between two messages | needs crowdwire, path
--
--	Bodies.start({                                                         -- once, in a controller of the game
--		crowd = ENEMIES, walkers = WALKERS,                                 -- the tables the server has; one of them is enough
--		make = function(kind) return Looks[kind]() end,                     -- a Model of parts, its pivot at the feet, looking to -Z
--		on = {                                                              -- all optional; body: id, kind, model, life (0 to 1), state, data
--			swing = function(body) end,                                     -- it raises its arm: show it, this is the warning
--			show = function(body, key) end,                                 -- Waves.show(id, key, value) on the server; body.data[key]
--			hurt = function(body) end,  down = function(body) Effects.play("poof", body.model) end,
--		},
--	})
--
-- The server sends numbers ten times a second and only for what is near. Nothing here collides, is touched or can be hit by a
-- ray: who was hit is decided by the server. A body nobody hears of for 0.7 seconds goes away, so a lost message heals itself.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local CrowdWire = require("./CrowdWire")
local Path = require("./Path")

type Shape = { model: Model, parts: { BasePart }, offsets: { CFrame } }
export type Body = {
	id: number, kind: string, model: Model, life: number, state: string, shape: Shape, from: CFrame, to: CFrame, shown: CFrame, at: number, seen: number,
	way: Path.Path?, move: { from: number, at: number, speed: number, till: number, after: number }, hop: number,
	data: { [string]: any }, list: string, -- data: what Waves.show said; list: "crowd" or "walkers"
}
export type Options = {
	crowd: any?,
	walkers: any?,
	make: ((kind: string) -> Model)?,
	on: { [string]: (body: Body, key: string?) -> () }?,
	parent: Instance?,
}

local GLIDE = 0.13 -- a little longer than the pause between two messages, so nobody stops in between
local LOST = 0.7
local KEPT = 40 -- bodies of one kind that wait to be used again

local Bodies = {}
local options: Options = {}
local crowd: { [number]: Body }, walkers: { [number]: Body } = {}, {}
local free: { [string]: { Shape } } = {}
local folder: Instance

-- A simple figure for the first try: a block with two eyes. Looks made by hand are better, see `make`.
function Bodies.plain(size: Vector3, color: Color3?): Model
	local model = Instance.new("Model")
	local function part(name: string, extent: Vector3, at: CFrame, tint: Color3)
		local made = Instance.new("Part")
		made.Name, made.Size, made.CFrame, made.Color = name, extent, at, tint
		made.TopSurface, made.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
		made.Parent = model
		return made
	end
	part("Body", size, CFrame.new(0, size.Y / 2, 0), color or Color3.fromHex("5E8C61"))
	for _, side in { -1, 1 } do
		part("Eye", Vector3.new(size.X * 0.16, size.Y * 0.2, 0.2), CFrame.new(side * size.X * 0.2, size.Y * 0.68, -size.Z / 2), Color3.fromHex("1E2420"))
	end
	model.WorldPivot = CFrame.new() -- at the feet; it counts because the model has no PrimaryPart
	return model
end

local function tell(what: string, body: Body, key: string?)
	local call = options.on and options.on[what]
	if call then
		task.spawn(call, body, key)
	end
end

-- A body that waits, or a new one. Where its parts sit is measured only once.
local function build(kind: string): Shape
	local waiting: { Shape } = free[kind] or {}
	local used: Shape? = table.remove(waiting)
	if used then
		return used
	end
	local rules = (options.crowd or {})[kind] or (options.walkers or {})[kind]
	local model = if options.make then options.make(kind) else Bodies.plain(rules.size, rules.color)
	model.Name = kind
	local shape: Shape, pivot = { model = model, parts = {}, offsets = {} }, model:GetPivot()
	local jointed = model:GetAttribute("Creature") ~= nil -- its pieces hang on joints: only the root is moved, the rest follows
	for _, part in model:GetDescendants() do
		if part:IsA("BasePart") and (not jointed or part == model.PrimaryPart) then
			part.Anchored, part.CanCollide, part.CanTouch, part.CanQuery = true, false, false, false
			table.insert(shape.parts, part)
			table.insert(shape.offsets, (pivot:ToObjectSpace(part.CFrame)))
		end
	end
	return shape
end

local function add(id: number, kind: string, at: CFrame, list: string): Body
	local shape = build(kind)
	local body: Body = {
		id = id, kind = kind, model = shape.model, shape = shape, life = 1, state = "walk", from = at, to = at, shown = at,
		at = os.clock(), seen = os.clock(), way = nil, move = { from = 0, at = 0, speed = 0, till = math.huge, after = 0 }, data = {}, list = list, hop = tonumber(shape.model:GetAttribute("Hop")) or 0.5,
	}
	shape.model.Parent = folder
	tell("born", body)
	return body
end

local function remove(list: { [number]: Body }, id: number, how: string?)
	local body = list[id]
	if body then
		list[id] = nil
		if not body.model.PrimaryPart then
			body.model.WorldPivot = body.shown -- its parts were moved one by one, the pivot does not follow by itself
		end
		if how then
			tell(how, body)
		end
		tell("gone", body)
		body.model.Parent = nil
		local rest = free[body.kind] or {}
		free[body.kind] = rest
		if #rest < KEPT then
			table.insert(rest, body.shape)
		else
			body.model:Destroy()
		end
	end
end

local function hearCrowd(list: { CrowdWire.Seen })
	for _, seen in list do
		local at = CFrame.new(seen.place) * CFrame.Angles(0, seen.look, 0)
		local known = crowd[seen.id]
		if known and known.kind ~= seen.kind then
			remove(crowd, seen.id)
			known = nil
		end
		if not known and seen.state == "down" then
			continue -- it fell before anybody here saw it
		end
		local body: Body = known or add(seen.id, seen.kind, at, "crowd")
		if not known then
			crowd[seen.id] = body
			body.life = seen.life
		end
		body.from, body.to, body.at, body.seen = body.shown, at, os.clock(), os.clock()
		if seen.life < body.life then
			body.life = seen.life
			tell("hurt", body)
		end
		body.life = seen.life
		if seen.state ~= body.state then
			body.state = seen.state
			if seen.state == "down" then
				remove(crowd, seen.id, "down")
			else
				tell(seen.state, body)
			end
		end
	end
end

local ways: { [string]: Path.Path } = {}
local function wayOf(name: string): Path.Path
	if not ways[name] then
		local board = ReplicatedStorage:WaitForChild("State"):WaitForChild("Waves")
		local points = {}
		for _, text in string.split(tostring(board:GetAttribute(`Way_{name}`)), ";") do
			local x, y, z = string.match(text, "(.+),(.+),(.+)")
			table.insert(points, Vector3.new(tonumber(x) or 0, tonumber(y) or 0, tonumber(z) or 0))
		end
		ways[name] = Path.new(points)
	end
	return ways[name]
end

local function hearWaves(news: { any }, whole: boolean)
	if whole then
		for id in table.clone(walkers) do
			remove(walkers, id)
		end
	end
	for _, line in news do
		local what, id = line[1], line[2]
		local body = walkers[id]
		if what == "born" and not body then
			local way = wayOf(line[4])
			local new = add(id, line[3], CFrame.new(way.points[1]), "walkers")
			new.way, new.life, new.data = way, line[8], line[11] or {}
			new.move = { from = line[5], at = line[6], speed = line[7], till = line[9], after = line[10] }
			walkers[id] = new
			for key in new.data do
				tell("show", new, key)
			end
		elseif body and what == "speed" then
			body.move = { from = line[3], at = line[4], speed = line[5], till = line[6], after = line[7] }
		elseif body and what == "show" then
			body.data[line[3]] = line[4]
			tell("show", body, line[3])
		elseif body and what == "hurt" then
			body.life = line[3]
			tell("hurt", body)
		elseif body and what == "gone" then
			remove(walkers, id, if line[3] == "defeated" then "down" else line[3])
		end
	end
end

local function draw()
	local now, server = os.clock(), workspace:GetServerTimeNow()
	local parts: { BasePart }, places: { CFrame } = {}, {}
	local function show(body: Body, at: CFrame, moving: boolean)
		body.shown = at
		-- a small hop makes a walk out of a glide; the way itself stays exact
		local up = if moving then at * CFrame.new(0, math.abs(math.sin(now * 9 + body.id)) * body.hop, 0) else at
		for index, part in body.shape.parts do
			table.insert(parts, part)
			table.insert(places, up * body.shape.offsets[index])
		end
	end
	for id, body in table.clone(crowd) do
		if now - body.seen > LOST then
			remove(crowd, id)
		else
			local far = (body.to.Position - body.from.Position).Magnitude
			show(body, if far > 30 then body.to else body.from:Lerp(body.to, math.min(1.15, (now - body.at) / GLIDE)), far > 0.2)
		end
	end
	for _, body in walkers do
		local way = body.way :: Path.Path
		local move = body.move
		local place, along = way:at(CrowdWire.along(move, server))
		local pace = if server > move.till then move.after else move.speed
		-- whoever is pushed goes backwards for a moment and looks ahead; whoever turned round for longer looks where he goes
		local back = pace < 0 and (move.till - move.at > 0.5 or server > move.till)
		show(body, CFrame.lookAlong(place, if back then -along else along), pace ~= 0)
	end
	if #parts > 0 then
		workspace:BulkMoveTo(parts, places, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

-- One of them by its number, for the sign of an ability: list is "crowd" or "walkers".
function Bodies.find(list: string, id: number): Body?
	return if list == "crowd" then crowd[id] else walkers[id]
end

-- Everything that is drawn now, for life bars, a map in the corner, or the aim of a tower.
function Bodies.all(): { Body }
	local all = {}
	for _, list in { crowd, walkers } do
		for _, body in list do
			table.insert(all, body)
		end
	end
	return all
end

function Bodies.start(given: Options)
	options = given
	folder = given.parent or Instance.new("Folder")
	if not given.parent then
		folder.Name = "Enemies"
		folder.Parent = workspace
	end
	local lines = CrowdWire.lines()
	if given.crowd then
		local wire = CrowdWire.new(given.crowd)
		lines.kitCrowd:listen(function(message: buffer)
			hearCrowd(wire.read(message))
		end)
	end
	if given.walkers then
		lines.kitWaves:listen(hearWaves)
		lines.kitWavesWanted:send()
	end
	RunService.PreRender:Connect(draw)
end

return Bodies

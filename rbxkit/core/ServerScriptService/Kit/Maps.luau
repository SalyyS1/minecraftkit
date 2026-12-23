--!strict
-- @part maps | the maps of a round game: checked at the start, chosen, loaded piece by piece, thrown away as a whole | needs log
-- Maps lie in ServerStorage.Maps, one Model or Folder each. What a map must bring along (the map contract):
--
--	attributes   Title (shown in the vote), Makers, Least and Most (players it is good for)
--	parts        with the tag "Spawn": more than players on a server; everything anchored
--	             "Field": one invisible part around the playing field; who leaves it is out
--
--	Maps.start({ players = 12 })                     -- a map that breaks the contract is left out and told, the game goes on
--	Maps.choices(3)                                   -- ids for a vote, never the map that was just played
--	local map = Maps.loadAsync("docks")               -- stands in Workspace.Map; nil when that failed
--	Maps.spawns()                                     -- CFrames in random order
--	Maps.clear()
local ServerStorage = game:GetService("ServerStorage")
local Log = require("./Log")

export type Info = { id: string, title: string, makers: string, least: number, most: number }

local SLICE = 0.003 -- seconds of work per frame while a map is put into the world

local Maps = {}
local list: { [string]: { info: Info, source: Instance } } = {}
local current: Instance? = nil
local lastId = ""
local random = Random.new()

local function tagged(map: Instance, tag: string): { BasePart }
	local found = {}
	for _, part in map:GetDescendants() do
		if part:IsA("BasePart") and part:HasTag(tag) then
			table.insert(found, part)
		end
	end
	return found
end

-- What is wrong with a map, as sentences. The check before publishing uses the same function.
function Maps.check(map: Instance, players: number): { string }
	local problems = {}
	local title = map:GetAttribute("Title")
	if type(title) ~= "string" or title == "" then
		table.insert(problems, "the attribute Title is missing")
	end
	local spawns = #tagged(map, "Spawn")
	if spawns <= players then
		table.insert(problems, `{spawns} parts with the tag Spawn for {players} players; it needs more than players`)
	end
	local loose = 0
	for _, part in map:GetDescendants() do
		if part:IsA("BasePart") and not part.Anchored and not part:HasTag("Loose") then
			loose += 1
		elseif part:IsA("LuaSourceContainer") then
			table.insert(problems, `a script inside the map: {part:GetFullName()}`)
		end
	end
	if loose > 0 then
		table.insert(problems, `{loose} parts are not anchored (parts that shall move get the tag Loose)`)
	end
	return problems
end

function Maps.start(options: { players: number, folder: Instance? })
	list = {}
	local folder = options.folder or ServerStorage:FindFirstChild("Maps")
	for _, map in if folder then folder:GetChildren() else {} do
		local problems = Maps.check(map, options.players)
		if #problems > 0 then
			Log.warn("Maps", `"{map.Name}" is left out: {table.concat(problems, "; ")}`)
		else
			list[map.Name] = {
				source = map,
				info = {
					id = map.Name,
					title = map:GetAttribute("Title") :: string,
					makers = tostring(map:GetAttribute("Makers") or ""),
					least = tonumber(map:GetAttribute("Least")) or 1,
					most = tonumber(map:GetAttribute("Most")) or options.players,
				},
			}
		end
	end
end

function Maps.info(id: string): Info?
	return if list[id] then list[id].info else nil
end

-- Up to `count` maps that fit this number of players. The last one comes again only when there is nothing else.
function Maps.choices(count: number, players: number?): { string }
	local fitting, all = {}, {}
	for id, entry in list do
		table.insert(all, id)
		local many = players or entry.info.least
		if id ~= lastId and many >= entry.info.least and many <= entry.info.most then
			table.insert(fitting, id)
		end
	end
	local pool = if #fitting > 0 then fitting else all
	table.sort(pool)
	random:Shuffle(pool)
	return table.move(pool, 1, math.min(count, #pool), 1, {})
end

function Maps.clear()
	if current then
		current:Destroy()
		current = nil
	end
end

-- Puts a copy into the world, a few milliseconds of work per frame, so nobody stutters.
function Maps.loadAsync(id: string): Instance?
	local entry = list[id]
	if not entry then
		return nil
	end
	Maps.clear()
	local copy = entry.source:Clone()
	local pieces = copy:GetChildren()
	for _, piece in pieces do
		piece.Parent = nil
	end
	copy.Name = "Map"
	copy.Parent = workspace
	current, lastId = copy, id
	local started = os.clock()
	for _, piece in pieces do
		if current ~= copy then
			return nil -- the round was given up meanwhile
		end
		piece.Parent = copy
		if os.clock() - started > SLICE then
			task.wait()
			started = os.clock()
		end
	end
	return copy
end

-- Places to stand, three studs above the marks, mixed.
function Maps.spawns(): { CFrame }
	local map, places = current, {}
	for _, part in if map then tagged(map, "Spawn") else {} do
		table.insert(places, part.CFrame + Vector3.new(0, part.Size.Y / 2 + 3, 0))
	end
	random:Shuffle(places)
	return places
end

-- Is this place inside the field of the map? Without a part named Field everything is inside.
function Maps.inside(place: Vector3): boolean
	local field = if current then current:FindFirstChild("Field", true) else nil
	if not field or not field:IsA("BasePart") then
		return true
	end
	local at, half = field.CFrame:PointToObjectSpace(place), field.Size / 2
	return math.abs(at.X) <= half.X and math.abs(at.Y) <= half.Y and math.abs(at.Z) <= half.Z
end

return Maps

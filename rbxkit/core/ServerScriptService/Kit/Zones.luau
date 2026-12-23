--!strict
-- @part zones | who stands in which area: safe zone, shop, boss room; areas are parts with the tag Zone | needs
--
--	Zones.start()                                                 -- parts with the tag Zone and the attribute Name
--	Zones.onEnter("safe", function(player) end)     Zones.onLeave("safe", function(player) end)
--	if Zones.isIn(player, "safe") then ... end      Zones.players("bossroom")
--
-- Looks five times a second whether the figure stands inside the box, also a turned one. The parts are invisible, anchored
-- and touch nothing (CanCollide, CanTouch, CanQuery off). A player has the attribute Zone with the name of his area, so his
-- own device can change music and light without any message. Where two areas overlap, the smaller one counts for that.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

type Call = { name: string, enter: boolean, call: (player: Player) -> () }

local EVERY = 0.2

local Zones = {}
local calls: { Call } = {}
local inside: { [Player]: { [string]: boolean } } = {}

local function holds(part: BasePart, place: Vector3): boolean
	local at, half = part.CFrame:PointToObjectSpace(place), part.Size / 2
	return math.abs(at.X) <= half.X and math.abs(at.Y) <= half.Y and math.abs(at.Z) <= half.Z
end

local function tell(player: Player, name: string, enter: boolean)
	for _, entry in calls do
		if entry.name == name and entry.enter == enter then
			task.spawn(entry.call, player)
		end
	end
end

local function look(player: Player)
	local character = player.Character
	local place = if character then character:GetPivot().Position else nil
	local new: { [string]: boolean } = {}
	local smallest, best = math.huge, nil :: string?
	for _, part in if place then CollectionService:GetTagged("Zone") else {} do
		local name = part:GetAttribute("Name")
		if place and part:IsA("BasePart") and type(name) == "string" and holds(part, place) then
			new[name] = true
			local room = part.Size.X * part.Size.Y * part.Size.Z
			if room < smallest then
				smallest, best = room, name
			end
		end
	end
	local old = inside[player] or {}
	inside[player] = new
	if player:GetAttribute("Zone") ~= best then
		player:SetAttribute("Zone", best)
	end
	for name in old do
		if not new[name] then
			tell(player, name, false)
		end
	end
	for name in new do
		if not old[name] then
			tell(player, name, true)
		end
	end
end

function Zones.onEnter(name: string, call: (player: Player) -> ())
	table.insert(calls, { name = name, enter = true, call = call })
end

function Zones.onLeave(name: string, call: (player: Player) -> ())
	table.insert(calls, { name = name, enter = false, call = call })
end

function Zones.isIn(player: Player, name: string): boolean
	return inside[player] ~= nil and inside[player][name] == true
end

function Zones.players(name: string): { Player }
	local list = {}
	for player, mine in inside do
		if mine[name] then
			table.insert(list, player)
		end
	end
	return list
end

function Zones.start()
	Players.PlayerRemoving:Connect(function(player)
		for name in inside[player] or {} do
			tell(player, name, false)
		end
		inside[player] = nil
	end)
	task.spawn(function()
		while true do
			for _, player in Players:GetPlayers() do
				look(player)
			end
			task.wait(EVERY)
		end
	end)
end

return Zones

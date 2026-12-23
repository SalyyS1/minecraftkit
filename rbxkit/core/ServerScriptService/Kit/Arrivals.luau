--!strict
-- @part arrivals | is a player really here yet, and how he gets to a place: the ground first, then the figure | needs
-- Rounds and Damage use it; a door to another part of the world can use it too.
--
--	Arrivals.start()
--	if Arrivals.here(player) then ... end   -- false while the film before a game runs: do not attack him, do not begin without him
--	Arrivals.put(player, spot)              -- waits until the ground near `spot` has reached his device, then moves him
--	Arrivals.at(member)                     -- his place, nil while he is on his way
--	Arrivals.lobby(map)                     -- CFrame above a part with the tag Spawn that does not belong to the map
--
-- Since December 2026 Roblox shows films before free games; Player.Presence says when they are over. Whoever walks counts as
-- here too, and after a minute everybody does, because no round may wait for ever for a sign that does not come.
-- A member is a player or a bot (a table with `model`).
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

local FILM = 60 -- seconds

local Arrivals = {}
local here: { [Player]: boolean } = {}
local coming: { [Player]: number } = {}
local started = false

local function watch(player: Player)
	local began = os.clock()
	while player.Parent == Players and player.Presence == Enum.PlayerPresence.Loading and os.clock() - began < FILM do
		local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
		if humanoid and humanoid.MoveDirection.Magnitude > 0.1 then
			break
		end
		task.wait(0.2)
	end
	here[player] = player.Parent == Players or nil
end

function Arrivals.here(player: Player): boolean
	return here[player] == true
end

function Arrivals.figure(member: any): Model?
	return if typeof(member) == "Instance" then member.Character else member.model
end

function Arrivals.put(member: any, where: CFrame)
	if typeof(member) ~= "Instance" then
		member.model:PivotTo(where)
		return
	end
	local player: Player, number = member, (coming[member] or 0) + 1
	coming[player] = number
	task.spawn(function()
		pcall(function()
			player:RequestStreamAroundAsync(where.Position, 3) -- without it he may fall through ground that is not there yet
		end)
		if coming[player] == number then -- not sent somewhere else meanwhile
			if player.Character then
				player.Character:PivotTo(where)
			end
			coming[player] = nil
		end
	end)
end

function Arrivals.at(member: any): Vector3?
	local figure = Arrivals.figure(member)
	return if figure and figure.PrimaryPart and not coming[member] then figure:GetPivot().Position else nil
end

function Arrivals.lobby(map: Instance?): CFrame?
	local places: { CFrame } = {}
	for _, part in CollectionService:GetTagged("Spawn") do
		if part:IsA("BasePart") and part:IsDescendantOf(workspace) and not (map and part:IsDescendantOf(map)) then
			table.insert(places, part.CFrame + Vector3.new(0, part.Size.Y / 2 + 3, 0))
		end
	end
	return places[math.random(1, math.max(1, #places))]
end

function Arrivals.start()
	if started then
		return
	end
	started = true
	Players.PlayerAdded:Connect(watch)
	Players.PlayerRemoving:Connect(function(player)
		here[player], coming[player] = nil, nil
	end)
	for _, player in Players:GetPlayers() do
		task.spawn(watch, player)
	end
end

return Arrivals

--!strict
-- @part playerstates | a player sits, is slower, loaded or hidden for a while: his speed follows, all devices can see it | needs states
-- The only place that sets WalkSpeed, so that two causes never fight about it.
--
--	PlayerStates.put(player, "sits", 1.2)                     -- he stands still and can neither strike nor use an ability
--	PlayerStates.put(player, "slower", 3, 0.5)                -- half as fast; two of them are not a quarter
--	PlayerStates.put(player, "loaded", math.huge, 0.75)       -- until PlayerStates.clear(player, "loaded")
--	if PlayerStates.is(player, "hidden") then ... end
--	PlayerStates.speed(player, 22)                            -- better shoes: his own speed from now on, also in a new body
--
-- Every device can read the attribute State_sits of the player: the server time at which it ends, nil when it is over.
-- A new body begins without states. Without speed() the speed of the place (StarterPlayer) counts.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local StarterPlayer = game:GetService("StarterPlayer")
local States = require("@game/ReplicatedStorage/Kit/States")

local PlayerStates = {}
local PACE: { [string]: number } = { sits = 0 } -- states with a pace of their own
local states = States.new()
local names: { [Player]: { [string]: boolean } } = {}
local change: { [Player]: number } = {}
local bodies: { [Player]: Humanoid } = {}
local speeds: { [Player]: number } = {}
local running = false

local function human(player: Player): Humanoid?
	return player.Character and player.Character:FindFirstChildOfClass("Humanoid")
end

local function apply(player: Player)
	local now = workspace:GetServerTimeNow()
	for name in table.clone(names[player] or {}) do
		local till = states:till(player, name, now)
		player:SetAttribute(`State_{name}`, till)
		if not till then
			names[player][name] = nil
		end
	end
	change[player] = states:next(player, now)
	local humanoid = human(player)
	if humanoid then
		local pace = states:pace(player, now)
		humanoid.WalkSpeed = (speeds[player] or StarterPlayer.CharacterWalkSpeed) * math.max(0, pace)
		if humanoid.UseJumpPower then
			humanoid.JumpPower = if pace == 0 then 0 else StarterPlayer.CharacterJumpPower
		else
			humanoid.JumpHeight = if pace == 0 then 0 else StarterPlayer.CharacterJumpHeight
		end
	end
end

local function watch()
	if running then
		return
	end
	running = true
	RunService.Heartbeat:Connect(function()
		local now = workspace:GetServerTimeNow()
		for player, at in change do
			local body = human(player)
			if body and body ~= bodies[player] then
				local old = bodies[player]
				bodies[player] = body
				if old then
					PlayerStates.forget(player)
				end
			elseif now >= at then
				apply(player)
			end
		end
	end)
	Players.PlayerRemoving:Connect(function(player)
		states:forget(player)
		names[player], change[player], bodies[player], speeds[player] = nil, nil, nil, nil
	end)
end

function PlayerStates.put(player: Player, name: string, seconds: number, pace: number?)
	watch()
	local body = human(player)
	if body and bodies[player] and body ~= bodies[player] then
		PlayerStates.forget(player)
	end
	states:put(player, name, seconds, workspace:GetServerTimeNow(), pace or PACE[name])
	names[player] = names[player] or {}
	names[player][name] = true
	bodies[player] = body or bodies[player]
	apply(player)
end

function PlayerStates.speed(player: Player, studs: number)
	watch()
	speeds[player] = studs
	names[player] = names[player] or {}
	apply(player)
	bodies[player] = human(player) or bodies[player]
end

function PlayerStates.is(player: Player, name: string): boolean
	return states:is(player, name, workspace:GetServerTimeNow())
end

function PlayerStates.clear(player: Player, name: string)
	if names[player] then
		states:clear(player, name)
		apply(player)
	end
end

function PlayerStates.forget(player: Player)
	states:forget(player)
	if names[player] then
		apply(player)
	end
end

return PlayerStates

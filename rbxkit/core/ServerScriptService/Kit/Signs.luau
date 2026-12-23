--!strict
-- @part signs | tells everybody near that somebody is about to strike, before it lands; Combat and Abilities use it | needs abilitywire
-- Only devices that said they can show it get it (Client/Abilities does), so nothing piles up at a player who listens to nothing.
--
--	Signs.near(place, { what = "swing", who = player, id = "sword", at = now + 0.5 }, player)     -- not to himself, he saw it at once
--	Signs.to(player, row)
local Players = game:GetService("Players")
local AbilityWire = require("@game/ReplicatedStorage/Kit/AbilityWire")

local Signs = {}
local ready: { [Player]: boolean } = {}
local running: { () -> { { row: AbilityWire.Row, place: Vector3 } } } = {}
local started = false

function Signs.to(player: Player, row: AbilityWire.Row)
	if ready[player] then
		AbilityWire.lines().kitSign:send(player, row)
	end
end

function Signs.near(place: Vector3, row: AbilityWire.Row, except: Player?)
	for player in ready do
		local character = player.Character
		if player ~= except and character and (character:GetPivot().Position - place).Magnitude <= AbilityWire.SEEN then
			Signs.to(player, row)
		end
	end
end

-- `list` gives what lasts just now, for somebody who comes in the middle of it.
function Signs.lasting(list: () -> { { row: AbilityWire.Row, place: Vector3 } })
	table.insert(running, list)
end

function Signs.start()
	if started then
		return
	end
	started = true
	AbilityWire.lines().kitSignsWanted:listen(function(player: Player)
		if ready[player] then
			return
		end
		ready[player] = true
		for _, list in running do
			for _, one in list() do
				Signs.to(player, one.row)
			end
		end
	end)
	Players.PlayerRemoving:Connect(function(player)
		ready[player] = nil
	end)
end

return Signs

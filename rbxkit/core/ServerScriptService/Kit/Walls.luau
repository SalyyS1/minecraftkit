--!strict
-- @part walls | is a wall between two places; figures and things one can walk through stop nothing | needs
--
--	if not Walls.between(eyes, place) then ... end                  -- for blows, shots and everything that must not go through a wall
local Players = game:GetService("Players")

local Walls = {}
local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
params.RespectCanCollide = true -- leaves, water, signs

function Walls.between(from: Vector3, to: Vector3): boolean
	local figures = {}
	for _, player in Players:GetPlayers() do
		if player.Character then
			table.insert(figures, player.Character)
		end
	end
	params.FilterDescendantsInstances = figures
	return workspace:Raycast(from, to - from, params) ~= nil
end

return Walls

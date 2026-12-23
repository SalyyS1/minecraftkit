--!strict
-- @part touch | a player touches a part with a tag: coins, traps, goals, buttons; checked by the server, once per moment | needs
-- Whoever decorates the world places such a part without code: a tag is enough.
--
--	Touch.on("Coin", { again = 30 }, function(player, part)           -- the same player gets the same coin after 30 s again
--		Wallet.earn(player, "coins", part:GetAttribute("Value") or 1, "Gameplay", "coin")
--	end)
--	Touch.on("Goal", { again = 3 }, function(player) Rounds.finish("goal", { player }) end)
--	Touch.traps()                                                       -- parts with the tag Kill
--
-- Touched comes from the device of the player, and a cheater can send it from anywhere. So the server measures again how
-- far his figure stands from the part. For a large part the nearest point counts, not the middle.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

export type Options = {
	again: number?, -- seconds until the same player may touch the same part again, 1 when missing
	reach: number?, -- studs the server still believes, 9 when missing (a figure is 5 high and the line is slow)
}

local Touch = {}

-- Distance from a place to the box of a part; 0 inside.
function Touch.distance(part: BasePart, place: Vector3): number
	local at, half = part.CFrame:PointToObjectSpace(place), part.Size / 2
	local x = math.max(0, math.abs(at.X) - half.X)
	local y = math.max(0, math.abs(at.Y) - half.Y)
	local z = math.max(0, math.abs(at.Z) - half.Z)
	return math.sqrt(x * x + y * y + z * z)
end

-- The place of a living figure, or nil.
function Touch.where(player: Player): Vector3?
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if character and humanoid and humanoid.Health > 0 then
		return character:GetPivot().Position
	end
	return nil
end

function Touch.on(tag: string, options: Options, call: (player: Player, part: BasePart) -> ())
	local last: { [Player]: { [BasePart]: number } } = {}
	local links: { [Instance]: RBXScriptConnection } = {}
	local again, reach = options.again or 1, options.reach or 9

	local function add(part: Instance)
		if not part:IsA("BasePart") or links[part] then
			return
		end
		links[part] = part.Touched:Connect(function(hit: BasePart)
			local character = hit:FindFirstAncestorOfClass("Model")
			local player = character and Players:GetPlayerFromCharacter(character)
			local place = if player then Touch.where(player) else nil
			if not player or not place or Touch.distance(part, place) > reach then
				return
			end
			local mine = last[player] or {}
			last[player] = mine
			if os.clock() - (mine[part] or -math.huge) >= again then
				mine[part] = os.clock()
				call(player, part)
			end
		end)
	end
	for _, part in CollectionService:GetTagged(tag) do
		add(part)
	end
	CollectionService:GetInstanceAddedSignal(tag):Connect(add)
	CollectionService:GetInstanceRemovedSignal(tag):Connect(function(part)
		if links[part] then
			links[part]:Disconnect()
			links[part] = nil
		end
		for _, mine in last do
			mine[part :: BasePart] = nil
		end
	end)
	Players.PlayerRemoving:Connect(function(player)
		last[player] = nil
	end)
end

-- Parts with the tag Kill. A figure with a ForceField (just arrived) survives.
function Touch.traps()
	Touch.on("Kill", { again = 0.5 }, function(player)
		local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
		if humanoid then
			humanoid:TakeDamage(humanoid.MaxHealth)
		end
	end)
end

return Touch

--!strict
-- The server side of the ability test: knows which abilities the game has, brings the test player to where one of them works, and writes
-- down what really happened. The player's side asks through the RemoteFunction RbxPlayAbilities.
local CollectionService = game:GetService("CollectionService")
local LogService = game:GetService("LogService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local Own = require(script.Parent.Own)

local PLACES = 24 -- where something could be to use an ability on

return function(_context: any, say: any)
	local kit = ServerScriptService:FindFirstChild("Kit")
	local module = kit and kit:FindFirstChild("Abilities")
	local ok, abilities: any = pcall(function(): any
		return (require :: any)(module)
	end)
	local usable = ok and type(abilities) == "table" and type(abilities.list) == "function"
	local errors: { string } = {}
	LogService.MessageOut:Connect(function(message, kind)
		if kind == Enum.MessageType.MessageError and not string.find(message, "Failed to load", 1, true) then
			table.insert(errors, message)
		end
	end)
	local log: { any } = {}
	if usable then
		abilities.watch(function(who: any, event: any)
			local player = typeof(who) == "Instance" and who:IsA("Player")
			table.insert(log, { who = if player then who.Name else "enemy", name = event.name, id = event.id, at = event.at, why = event.why, hits = if event.hits then #event.hits else 0 })
		end)
	end
	local function stand(player: Player, at: CFrame)
		local character = player.Character
		if character then
			character:PivotTo(at)
		end
		-- the second player stands beside him and looks
		for _, other in Players:GetPlayers() do
			local body = other.Character
			if other ~= player and body then
				body:PivotTo(at * CFrame.new(9, 1, 6))
			end
		end
	end
	local function places(player: Player): { Vector3 }
		local list: { Vector3 }, seen: { [string]: boolean } = {}, {}
		local function add(item: Instance?)
			if item and item:IsA("PVInstance") and item:IsDescendantOf(workspace) then
				local at = item:GetPivot().Position
				local key = `{math.round(at.X / 4)} {math.round(at.Z / 4)}`
				if not seen[key] then
					seen[key] = true
					table.insert(list, at)
				end
			end
		end
		for _, tag in { "Carry", "Prompt", "Shop", "Npc", "Goal", "Door" } do
			for _, item in CollectionService:GetTagged(tag) do
				add(item)
			end
		end
		for _, item in workspace:GetDescendants() do
			if item:IsA("ProximityPrompt") then
				add(item.Parent)
			elseif item:IsA("SpawnLocation") then
				add(item)
			end
		end
		return table.move(list, 1, math.min(#list, PLACES), 1, {})
	end
	local function may(player: Player, id: string): (boolean, string)
		local fine, allowed, why = pcall(abilities.may, player, id)
		return fine and allowed == true, if fine then tostring(why) else ""
	end
	local desk = Instance.new("RemoteFunction")
	desk.Name = "RbxPlayAbilities"
	local before: any = nil
	desk.OnServerInvoke = function(player: Player, question: string, a: any): any
		if question == "list" then
			local list = {}
			for _, one in if usable then abilities.list() else {} do
				table.insert(list, { id = one.id, name = one.card.name, time = one.card.time, against = one.card.against, try = one.deed.try ~= nil })
			end
			return list
		elseif question == "may" then
			return { may(player, a) }
		elseif question == "find" then -- walks from place to place until it works somewhere
			for _, one in abilities.list() do
				if one.id == a and one.deed.try then
					pcall(one.deed.try, player)
					task.wait(0.3)
					if may(player, a) then
						return true
					end
				end
			end
			for _, at in places(player) do
				for _, away in { 5, 9 } do
					stand(player, CFrame.lookAt(at + Vector3.new(0, 4, away), at + Vector3.new(0, 4, 0)))
					task.wait(0.35)
					if may(player, a) then
						return true
					end
				end
			end
			return false
		elseif question == "log" then
			return table.move(log, a, #log, 1, {})
		elseif question == "count" then
			return #log
		elseif question == "errors" then
			local list = errors
			errors = {}
			return list
		elseif question == "own" then
			before = Own.read(player)
			return true
		elseif question == "gain" then
			local words = {}
			for _, change in Own.compare(before or {}, Own.read(player)) do
				if change.kind == "goods" and change.more > 0 then
					table.insert(words, `{change.name} {change.old} to {change.new}`)
				end
			end
			return words
		elseif question == "beside" then
			local character = player.Character
			if character then
				stand(player, character:GetPivot())
			end
			return true
		end
		return nil
	end
	desk.Parent = ReplicatedStorage
	say("desk", { open = true })
end

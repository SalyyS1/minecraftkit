--!strict
-- The server side of the stage: answers questions about the asking player and writes down what he owns, ten times a second.
-- The player's side asks through the RemoteFunction RbxPlayDesk: own, changes, click, put, health, loaded.
--	Desk.open(context, say)
local Own = require(script.Parent.Own)

local Desk = {}

function Desk.open(context: any, say: any)
	local desk = Instance.new("RemoteFunction")
	desk.Name = "RbxPlayDesk"
	local snaps: { any } = {}
	desk.OnServerInvoke = function(player: Player, question: string, a: any, ...: any): any
		if question == "own" then
			table.insert(snaps, Own.read(player))
			return #snaps
		elseif question == "changes" then
			return Own.compare(snaps[a] or {}, Own.read(player))
		elseif question == "click" then
			context.FireEvent(a, "MouseClick", player)
			return true
		elseif question == "put" then
			local character = player.Character
			if character then
				pcall(player.RequestStreamAroundAsync, player, a, 1)
				character:PivotTo(CFrame.new(a))
			end
			return character ~= nil
		elseif question == "health" then
			local human = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
			if human then
				human.Health = a
			end
			return human ~= nil
		elseif question == "loaded" then
			return Own.loaded(player)
		end
		return nil
	end
	desk.Parent = game:GetService("ReplicatedStorage")
	-- the purse of every player, ten times a second
	task.spawn(function()
		local last: { [Player]: Own.List } = {}
		while true do
			for _, player in game:GetService("Players"):GetPlayers() do
				local now = Own.read(player)
				if last[player] then
					local changes = {}
					for _, change in Own.compare(last[player], now) do
						if change.kind ~= "clock" then
							table.insert(changes, change)
						end
					end
					if #changes > 0 then
						say("own", { player = player.Name, changes = changes })
					end
				end
				last[player] = now
			end
			task.wait(0.1)
		end
	end)
end

return Desk

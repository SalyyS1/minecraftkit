--!strict
-- Starts the scripts of the place on one side, in the order of a real session. With a test script on the stage the engine
-- leaves that to us; a script starts when it is switched off and on again.
--	Boot.start("server")      Boot.start("client")      gives the number of scripts it started
local Boot = {}

local function runsHere(item: any, side: string): boolean
	if not item:IsA("BaseScript") or not item.Enabled then
		return false
	end
	local context = item.RunContext
	if item:IsA("LocalScript") then
		return side == "client"
	elseif context == Enum.RunContext.Client then
		return side == "client"
	elseif context == Enum.RunContext.Server then
		return side == "server"
	end
	return side == "server" and context == Enum.RunContext.Legacy
end

local SERVER = { "ServerScriptService", "Workspace", "ServerStorage", "ReplicatedStorage", "ReplicatedFirst", "Lighting" }
local CLIENT = { "ReplicatedFirst", "TextChatService", "ReplicatedStorage", "Workspace", "Lighting" }

function Boot.start(side: string): number
	local count = 0
	local function wake(root: Instance?, legacy: boolean)
		for _, item: any in if root then root:GetDescendants() else {} do
			if runsHere(item, side) and (legacy or side == "client" or item.RunContext ~= Enum.RunContext.Legacy) then
				count += 1
				item.Enabled = false
				item.Enabled = true
			end
		end
	end
	for _, name in if side == "server" then SERVER else CLIENT do
		wake(game:GetService(name :: any), name == "ServerScriptService" or name == "Workspace")
	end
	if side == "client" then
		local player = game:GetService("Players").LocalPlayer :: any
		wake(player:FindFirstChild("PlayerScripts"), true)
	end
	return count
end

return Boot

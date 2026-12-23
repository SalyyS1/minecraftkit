--!strict
-- The server side of the forger: a slow data store at the start, errors of the server, a rich purse, touches that never happened.
local LogService = game:GetService("LogService")
local Players = game:GetService("Players")
local ServerScriptService = game:GetService("ServerScriptService")
local Own = require(script.Parent.Own)

local MONEY = { "coin", "cash", "gold", "money", "gem", "token", "point", "buck", "credit", "crystal", "diamond", "shell", "pearl", "ticket", "star" }

return function(context: any, say: any)
	local ReplicatedStorage = game:GetService("ReplicatedStorage")
	local slow = context.Slow or 3
	context.OnRequest(function(request: any)
		if request.Service == "DataStoreService" and os.clock() < (script:GetAttribute("Until") or 0) then
			task.wait(slow)
		end
		return nil
	end)
	script:SetAttribute("Until", os.clock() + 2)
	local errors: { string } = {}
	if context.OnError then -- the stand-ins of Lune have no log
		context.OnError(function(message: string)
			table.insert(errors, message)
		end)
	else
		LogService.MessageOut:Connect(function(message, kind)
			if kind == Enum.MessageType.MessageError and not string.find(message, "Failed to load", 1, true) then
				table.insert(errors, message)
			end
		end)
	end
	local desk = Instance.new("RemoteFunction")
	desk.Name = "RbxPlayForge"
	local kit = ServerScriptService:FindFirstChild("Kit")
	local function kitModule(name: string): any
		local module = kit and kit:FindFirstChild(name)
		if not module then
			return nil
		end
		local ok, value = pcall(function(): any
			return (require :: any)(module)
		end)
		return if ok then value else nil
	end
	local snaps: { any } = {}
	local fresh: any = nil -- the save as it was when he came
	local function copy(value: any): any
		if type(value) ~= "table" then
			return value
		end
		local out = {}
		for key, member in value do
			out[key] = copy(member)
		end
		return out
	end
	desk.OnServerInvoke = function(player: Player, question: string, a: any, b: any): any
		if question == "errors" then
			local list = errors
			errors = {}
			return list
		elseif question == "far" then -- a floor where nothing else is
			local floor = workspace:FindFirstChild("TestFar") :: any
			if not floor then
				floor = Instance.new("Part")
				floor.Name, floor.Anchored, floor.Size, floor.CFrame = "TestFar", true, Vector3.new(60, 2, 60), CFrame.new(3000, 200, 3000)
				floor.Parent = workspace
			end
			if player.Character then
				player.Character:PivotTo(CFrame.new(3000, 205, 3000))
			end
			return true
		elseif question == "fresh" then
			local data = kitModule("PlayerData")
			fresh = if data and Own.loaded(player) then copy(data.get(player)) else nil
			return fresh ~= nil
		elseif question == "rich" then -- everything as on the first day, and a full purse
			local data = kitModule("PlayerData")
			if not data or type(data.update) ~= "function" or not Own.loaded(player) then
				return nil
			end
			local set: { string } = {}
			local ok = pcall(data.update, player, function(save: any)
				for key, value in fresh or {} do
					if not string.find(tostring(key), "^_") then
						save[key] = copy(value)
					end
				end
				local function fill(holder: any, front: string, depth: number)
					for key, value in holder do
						local name = string.lower(tostring(key))
						if type(value) == "number" and depth < 3 then
							for _, word in MONEY do
								if string.find(name, word, 1, true) then
									holder[key] = 100000
									table.insert(set, front .. tostring(key))
									break
								end
							end
						elseif type(value) == "table" and depth < 2 then
							fill(value, front .. tostring(key) .. ".", depth + 1)
						end
					end
				end
				fill(save, "", 0)
			end)
			return if ok and #set > 0 then set else nil
		elseif question == "own" then
			table.insert(snaps, Own.read(player))
			return #snaps
		elseif question == "changes" then
			return Own.compare(snaps[a] or {}, Own.read(player))
		elseif question == "touch" then
			-- what a cheater does: tells the server that his foot touched a thing at the other end of the map
			local part = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
			if part then
				for _ = 1, b or 1 do
					context.FireEvent(a, "Touched", part)
				end
			end
			return part ~= nil
		elseif question == "prompt" then
			context.FireEvent(a, "Triggered", player)
			return true
		elseif question == "listeners" then
			local parts, prompts = {}, {}
			for _, item in workspace:GetDescendants() do
				if item:IsA("BasePart") and item:FindFirstChildOfClass("TouchTransmitter" :: any) and not Players:GetPlayerFromCharacter(item.Parent :: any) and #parts < 40 then
					table.insert(parts, item)
				elseif item:IsA("ProximityPrompt") and #prompts < 12 then
					table.insert(prompts, item)
				end
			end
			return { parts = parts, prompts = prompts }
		elseif question == "twin" then -- a second new player who does nothing: what does everybody get?
			local twin = context.Join({ identity = { name = "Twin", userId = 4999 } })
			local waited = 0
			while waited < 12 and (Own.loaded(twin) == false) do
				waited += task.wait(0.2)
			end
			task.wait(1)
			local list = Own.read(twin)
			local changes = Own.compare(list, Own.read(player))
			context.Leave(twin)
			return changes
		elseif question == "messages" then
			local folder = ReplicatedStorage:FindFirstChild("Kit")
			local module = folder and folder:FindFirstChild("Net")
			local ok, net: any = pcall(function(): any
				return (require :: any)(module)
			end)
			if not ok or type(net) ~= "table" or type(net.describe) ~= "function" then
				return nil
			end
			local list = {}
			for _, row in net.describe() do
				table.insert(list, { name = row.name, from = row.from, heard = row.heard, rate = row.rate, burst = row.burst, answer = row.answer, say = row.say })
			end
			return list
		end
		return nil
	end
	desk.Parent = ReplicatedStorage
	say("desk", { open = true })
end

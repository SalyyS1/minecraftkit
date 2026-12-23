--!strict
-- THE RETURNER: plays, leaves in the middle, comes back to the same server, to another server, and while the stores of Roblox fail.
-- Runs on a server alone. The tool outside starts it several times and carries the content of the data stores from one run to the next.
-- Context.Phase: "first" (play, leave, come back), "other" (another server with the saved data), "broken" (the stores fail for a while),
-- "unsaved" (writing fails while he leaves), "locked" (his save is still open somewhere else).
local CollectionService = game:GetService("CollectionService")
local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local Own = require(script.Parent.Own)
local Values = require(script.Parent.Values)

local ID = 6001
local MONEY = { "coin", "cash", "gold", "money", "gem", "token", "point", "buck", "credit", "crystal", "shell", "pearl", "ticket", "star", "xp", "level" }

return function(context: any, say: any)
	local phase = context.Phase or "first"
	local failing: string? = nil -- "all" or "writes"
	local keys: { [string]: { any } } = {}
	local asked, refused = 0, 0
	context.OnRequest(function(request: any): string?
		if request.Service ~= "DataStoreService" then
			return nil
		end
		if request.Key and request.Name then
			keys[`{request.Name}|{request.Scope}|{request.Key}`] = { request.Name, request.Scope, request.Key }
		end
		asked += 1
		local writes = request.Method ~= "GetAsync" and request.Method ~= "GetSortedAsync"
		if failing == "all" or (failing == "writes" and writes) then
			refused += 1
			task.wait(0.4)
			return "502: API Services rejected request with error. HTTP 502 (Bad Gateway)"
		end
		return nil
	end)

	local kicked: string? = nil
	local function come(): Player
		local player = context.Join({ identity = { name = "Returner", userId = ID } })
		return player
	end
	-- Waits for the save. How long did it take, and did it come at all?
	local function ready(player: Player, patience: number): (boolean, number)
		local begun = os.clock()
		while os.clock() - begun < patience do
			if player.Parent ~= Players then
				return false, os.clock() - begun
			end
			local loaded = Own.loaded(player)
			if loaded ~= false and os.clock() - begun > (if loaded == nil then 2 else 0) then
				task.wait(0.3)
				return true, os.clock() - begun
			end
			task.wait(0.1)
		end
		return false, os.clock() - begun
	end
	local function things(player: Player): any
		local list = {}
		for path, value in Own.read(player) do
			if string.sub(path, -1) ~= "#" and Own.kind(path) == "goods" and not string.find(path, "%._") then
				list[path] = value
			end
		end
		return list
	end
	local function stores(): any
		local out: any = {}
		for _, row in keys do
			local ok, value = pcall(function()
				return (DataStoreService:GetDataStore(row[1], row[2]) :: any):GetAsync(row[3])
			end)
			if ok and value ~= nil then
				out[row[1]] = out[row[1]] or {}
				local scope = if row[2] == nil or row[2] == "" then "global" else row[2]
				out[row[1]][scope] = out[row[1]][scope] or {}
				out[row[1]][scope][row[3]] = value
			end
		end
		return out
	end

	-- Earns something honestly: stands on coins, goes through checkpoints, buys what he can pay. most = 1 is one single thing.
	local function earn(player: Player, most: number?)
		local character = player.Character or player.CharacterAdded:Wait()
		character:WaitForChild("HumanoidRootPart")
		task.wait(0.5)
		local done = 0
		for _, tag in { "Checkpoint", "Coin", "Goal" } do
			local list: { any } = CollectionService:GetTagged(tag)
			table.sort(list, function(a, b)
				return (a:GetAttribute("Order") or 0) < (b:GetAttribute("Order") or 0)
			end)
			for i, item in list do
				if i <= 14 and item:IsA("PVInstance") and player.Character then
					player.Character:PivotTo(CFrame.new(item:GetPivot().Position + Vector3.new(0, 2.5, 0)))
					if context.Touch then -- the stand-ins of Lune have no physics
						context.Touch(item, player)
					end
					task.wait(0.35)
					done += 1
					if done >= (most or math.huge) then
						return
					end
				end
			end
		end
		local kit = ReplicatedStorage:FindFirstChild("Kit")
		local module = kit and kit:FindFirstChild("Net")
		local ok, net: any = pcall(function(): any
			return (require :: any)(module)
		end)
		if ok and type(net) == "table" and type(net.describe) == "function" then
			for _, row in net.describe() do
				if row.from == "client" and row.heard and not row.answer and #row.args >= 1 then
					local remote: any = nil
					for _, item in ReplicatedStorage:GetDescendants() do
						if item.Name == row.name and item:IsA("RemoteEvent") then
							remote = item
						end
					end
					for _, first in if remote then Values.right(row.args[1]) else {} do
						local values, plain = { first }, typeof(first) ~= "table" and typeof(first) ~= "Vector3"
						for i = 2, #row.args do
							values[i] = Values.right(row.args[i])[1]
							plain = plain and typeof(values[i]) ~= "table" and typeof(values[i]) ~= "Vector3"
						end
						if plain and done < 60 then
							done += 1
							context.FireEvent(remote, "OnServerEvent", player, table.unpack(values, 1, #row.args))
							task.wait(math.max(0.1, 1.05 / row.rate))
						end
					end
				end
			end
		end
	end
	-- When playing gave nothing, the purse gets a number of its own, so that there is something to lose.
	local function fill(player: Player): boolean
		local kit = ServerScriptService:FindFirstChild("Kit")
		local module = kit and kit:FindFirstChild("PlayerData")
		local ok, data: any = pcall(function(): any
			return (require :: any)(module)
		end)
		if not ok or type(data) ~= "table" or type(data.update) ~= "function" then
			return false
		end
		local done = pcall(data.update, player, function(save: any)
			for key, value in save do
				for _, word in MONEY do
					if type(value) == "number" and string.find(string.lower(tostring(key)), word, 1, true) then
						save[key] = value + 123
						break
					end
				end
			end
		end)
		return done
	end
	local function leave(player: Player)
		context.Leave(player)
		task.wait(0.4)
		player:Destroy()
	end

	if phase == "first" then
		task.wait(0.3)
		local player = come()
		local there, seconds = ready(player, 60)
		local fresh = things(player)
		earn(player)
		local after = things(player)
		local same = true
		for path, value in after do
			same = same and fresh[path] == value
		end
		if same then
			fill(player)
			after = things(player)
		end
		task.wait(0.2)
		say("again", { phase = "played", loaded = there, waited = seconds, fresh = fresh, had = after })
		-- what the store holds while he is still playing: another server would find this
		say("stores", { phase = "open", data = stores() })
		local last = things(player)
		leave(player)
		task.wait(7)
		local saved = stores()
		say("stores", { phase = "closed", data = saved, asked = asked })
		if next(saved) == nil and asked == 0 then
			say("again", { phase = "nothing saved" })
		end
		local back = come()
		local thereAgain, secondsAgain = ready(back, 90)
		task.wait(0.5)
		say("again", { phase = "same server", loaded = thereAgain, waited = secondsAgain, had = last, has = things(back) })
		-- a present for coming back at once would be a money machine
		local before = things(back)
		for _ = 1, 3 do
			leave(back)
			task.wait(7)
			back = come()
			ready(back, 90)
			task.wait(0.4)
		end
		say("again", { phase = "three times", had = before, has = things(back) })
	elseif phase == "other" then
		task.wait(0.3)
		local player = come()
		local there, seconds = ready(player, 90)
		task.wait(0.5)
		say("again", { phase = "other server", loaded = there, waited = seconds, has = things(player) })
	elseif phase == "locked" then
		task.wait(0.3)
		local player = come()
		local there, seconds = ready(player, 120)
		task.wait(0.5)
		say("again", { phase = "locked", loaded = there, gone = player.Parent ~= Players, waited = seconds, has = if there then things(player) else nil })
	elseif phase == "broken" then
		failing = "all"
		task.wait(0.3)
		local player = come()
		task.wait(12)
		local inGame, loaded = player.Parent == Players, Own.loaded(player)
		local meanwhile = if inGame then things(player) else nil
		if inGame and loaded ~= false then
			-- he can play although nothing was read: whatever happens now must not destroy his save
			-- (one coin only: with as much as before, a lost save would look like a kept one)
			pcall(earn, player, 1)
			meanwhile = things(player)
		end
		failing = nil
		task.wait(25)
		local later = if player.Parent == Players then things(player) else nil
		if player.Parent == Players then
			leave(player)
		end
		task.wait(9)
		local final = stores()
		local again = come()
		local there, seconds = ready(again, 90)
		task.wait(0.5)
		say("again", { phase = "broken", stayed = inGame, loaded = loaded, meanwhile = meanwhile, later = later, comesBack = there, waited = seconds, has = things(again), refused = refused })
		say("stores", { phase = "after the failure", data = final })
	elseif phase == "unsaved" then
		task.wait(0.3)
		local player = come()
		ready(player, 90)
		pcall(earn, player)
		fill(player)
		task.wait(0.3)
		local had = things(player)
		failing = "writes"
		leave(player)
		task.wait(9)
		failing = nil
		task.wait(20)
		local back = come()
		local there, seconds = ready(back, 90)
		task.wait(0.5)
		say("again", { phase = "unsaved", had = had, has = things(back), loaded = there, waited = seconds, refused = refused })
	end
	say("again", { phase = "end", asked = asked, refused = refused, kicked = kicked })
	print("@done")
end

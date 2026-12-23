--!strict
-- MANY PLAYERS AT ONCE: they walk to things, use prompts, send the messages of the game, die, leave and come back, all by dice with a
-- fixed seed. Runs on a server alone; the players have bodies and no screens. It counts errors, memory after cleaning up, messages and
-- bytes, script time per step, and looks for what keeps people alive who have left long ago.
local CollectionService = game:GetService("CollectionService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Values = require(script.Parent.Values)

local function size(value: any, depth: number): number
	local kind = typeof(value)
	if kind == "string" then
		return #value + 2
	elseif kind == "buffer" then
		return buffer.len(value) + 3
	elseif kind == "table" and depth < 8 then
		local sum = 2
		for key, member in value do
			sum += size(member, depth + 1) + (if type(key) == "string" then #key + 1 else 1)
		end
		return sum
	end
	return if kind == "boolean" or kind == "nil" then 1 elseif kind == "number" then 9 elseif kind == "Vector3" then 13 elseif kind == "CFrame" then 20 else 5
end

return function(context: any, say: any)
	local many, seconds = context.Many or 8, context.Length or 60
	local dice = Random.new(context.Seed or 7)
	local out, bytes, byName = 0, 0, {} :: { [string]: { any } }
	local function countOut(name: string, times: number, ...: any)
		local all = 0
		for i = 1, select("#", ...) do
			all += size((select(i, ...)), 0)
		end
		out += times
		bytes += times * (all + 8)
		local row = byName[name] or { 0, 0 }
		byName[name] = row
		row[1] += times
		row[2] += times * (all + 8)
	end
	local function spy(remote: Instance)
		if remote:IsA("RemoteEvent") or remote:IsA("UnreliableRemoteEvent") then
			pcall(function()
				context.Replace(remote, "FireClient", function(_, _, ...)
					countOut(remote.Name, 1, ...)
				end)
				context.Replace(remote, "FireAllClients", function(_, ...)
					countOut(remote.Name, #Players:GetPlayers(), ...)
				end)
			end)
		end
	end
	for _, item in ReplicatedStorage:GetDescendants() do
		spy(item)
	end
	ReplicatedStorage.DescendantAdded:Connect(spy)
	-- attributes travel too: to everybody who sees the thing
	local attributes = 0
	local function watch(item: Instance)
		item.AttributeChanged:Connect(function()
			attributes += #Players:GetPlayers()
		end)
	end
	for _, item in ReplicatedStorage:GetDescendants() do
		if item:IsA("Folder") or item:IsA("Configuration") then
			watch(item)
		end
	end

	local prompts: { any }, spots: { Vector3 } = {}, {}
	for _, item in workspace:GetDescendants() do
		if item:IsA("ProximityPrompt") and item.Parent and item.Parent:IsA("BasePart") then
			table.insert(prompts, item)
		end
	end
	for _, tag in { "Coin", "Checkpoint", "Goal", "Shop", "Npc", "Bounce", "Door", "Zone" } do
		for _, item in CollectionService:GetTagged(tag) do
			if item:IsA("PVInstance") and #spots < 60 then
				table.insert(spots, item:GetPivot().Position)
			end
		end
	end
	local home = workspace:FindFirstChildWhichIsA("SpawnLocation", true)
	local middle = if home then home.Position else Vector3.new(0, 10, 0)

	local left, joined, sent, deaths, used = 0, 0, 0, 0, 0
	local alive: { [Player]: boolean } = {}
	local function come(): Player
		joined += 1
		local player = context.Join({ identity = { name = `Crowd{joined}`, userId = 5000 + joined } })
		alive[player] = true
		return player
	end
	local function go(player: Player)
		alive[player] = nil
		left += 1
		context.Leave(player)
		task.delay(1, function() -- as Workspace.PlayerCharacterDestroyBehavior = Enabled does it in Roblox
			player:Destroy()
		end)
	end
	local messages: { any } = {}
	local function live(player: Player)
		while alive[player] do
			local character = player.Character
			local human = character and character:FindFirstChildOfClass("Humanoid")
			local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			local throw = dice:NextNumber()
			if human and root and human.Health > 0 then
				if throw < 0.55 or (#messages == 0 and #prompts == 0) then
					local goal = if #spots > 0 and dice:NextNumber() < 0.7 then spots[dice:NextInteger(1, #spots)] else middle + Vector3.new(dice:NextNumber(-60, 60), 0, dice:NextNumber(-60, 60))
					human:MoveTo(goal + Vector3.new(dice:NextNumber(-3, 3), 0, dice:NextNumber(-3, 3)))
					if dice:NextNumber() < 0.15 then
						human.Jump = true
					end
				elseif throw < 0.8 and #messages > 0 then
					local message = messages[dice:NextInteger(1, #messages)]
					local values, plain = {}, true
					for i, list in message.lists do
						values[i] = list[dice:NextInteger(1, math.max(1, #list))]
						plain = plain and typeof(values[i]) ~= "table" and typeof(values[i]) ~= "Vector3"
					end
					if plain then -- the engine lets a player without a screen send plain values only
						sent += 1
						context.FireEvent(message.remote, "OnServerEvent", player, table.unpack(values, 1, #message.lists))
					end
				elseif throw < 0.95 and #prompts > 0 then
					local prompt = prompts[dice:NextInteger(1, #prompts)]
					if (prompt.Parent.Position - root.Position).Magnitude < prompt.MaxActivationDistance then
						used += 1
						context.FireEvent(prompt, "Triggered", player)
						context.FireEvent(game:GetService("ProximityPromptService"), "PromptTriggered", prompt, player)
					else
						human:MoveTo(prompt.Parent.Position)
					end
				elseif throw > 0.985 then
					deaths += 1
					human.Health = 0
				end
			end
			task.wait(dice:NextNumber(0.4, 2.6))
		end
	end

	-- script time per step
	local steps, sum, worst, last, quiet = 0, 0, 0, nil :: number?, true
	RunService.Heartbeat:Connect(function()
		local now = context.WorkSeconds()
		if last and not quiet then
			local spent = now - last
			steps += 1
			sum += spent
			worst = math.max(worst, spent)
		end
		last = now
	end)

	task.wait(1) -- the services of the game are up now
	-- the messages players may send, with values that fit
	local kit = ReplicatedStorage:FindFirstChild("Kit")
	local module = kit and kit:FindFirstChild("Net")
	local ok, net: any = pcall(function(): any
		return (require :: any)(module)
	end)
	if ok and type(net) == "table" and type(net.describe) == "function" then
		for _, row in net.describe() do
			if row.from == "client" and row.heard then
				for _, item in ReplicatedStorage:GetDescendants() do
					if item.Name == row.name and (item:IsA("RemoteEvent") or item:IsA("UnreliableRemoteEvent")) then
						local lists = {}
						for i, check in row.args do
							lists[i] = Values.right(check)
						end
						table.insert(messages, { remote = item, lists = lists })
						break
					end
				end
			end
		end
	end
	local take = context.Census(1)
	local function census(): any
		quiet = true
		-- Only the few numbers that are needed: reading the whole text would cost more memory than the game itself.
		local raw: string = take(true)
		local info: any = { connections = {}, lua_heap_kb = tonumber(string.match(raw, '"lua_heap_kb":([%d%.]+)')) or 0, instances_live = tonumber(string.match(raw, '"instances_live":(%d+)')) or 0 }
		local list = string.match(raw, '"connections":(%[.-%]%])') or ""
		for where, by, event, on, count in string.gmatch(list, '%["([^"]*)","([^"]*)","([^"]*)","([^"]*)",(%d+)%]') do
			table.insert(info.connections, { where, by, event, on, tonumber(count) :: any })
		end
		task.wait(0.1)
		quiet = false
		return info
	end
	local empty = census()
	for _ = 1, many do
		task.spawn(live, come())
	end
	task.wait(math.min(20, seconds * 0.2))
	local early = census()
	local startOut, startBytes, startAttributes, startTime = out, bytes, attributes, os.clock()
	-- things that the server moves itself go to every player, again and again
	local pushed = 0
	do
		local before: { [BasePart]: CFrame } = {}
		for _, item in workspace:GetDescendants() do
			if item:IsA("BasePart") and item.Anchored then
				before[item] = item.CFrame
			end
		end
		task.wait(0.15)
		for item, cf in before do
			if item.Parent and item.CFrame ~= cf then
				pushed += 1
			end
		end
	end
	-- some leave, others come: the usual evening
	local ends = startTime + seconds * 0.8
	while os.clock() < ends do
		task.wait(math.min(math.clamp(60 / many, 2, 15), math.max(0.1, ends - os.clock())))
		local list = {}
		for player in alive do
			table.insert(list, player)
		end
		table.sort(list, function(a, b)
			return a.UserId < b.UserId
		end)
		go(list[dice:NextInteger(1, #list)])
		task.spawn(live, come())
	end
	local time = os.clock() - startTime
	local rate = { messages = (out - startOut) / time, bytes = (bytes - startBytes) / time, attributes = (attributes - startAttributes) / time }
	local late = census()
	local function grown(): { any }
		local before, rows = {}, {}
		for _, row in early.connections or {} do
			before[`{row[1]}|{row[3]}|{row[4]}`] = row[5]
		end
		for _, row in late.connections or {} do
			local old = before[`{row[1]}|{row[3]}|{row[4]}`] or 0
			if row[5] - old > math.max(6, left * 0.6) and not string.find(row[1], "RInterfaceFixtures", 1, true) then
				table.insert(rows, { where = row[1], event = row[3], on = row[4], from = old, to = row[5] })
			end
		end
		return rows
	end
	local rows = grown()
	for player in table.clone(alive) do
		go(player)
	end
	task.wait(4)
	local after = census()
	local kept = {}
	-- the filter is the class: whoever has left and is still reached from a table, a thread or a handler
	local okHolders, held = pcall(context.Holders, { "Player" }, 2)
	if okHolders then
		local info: any = if type(held) == "string" then HttpService:JSONDecode(held) else held
		for _, group in info.groups or {} do
			for _, way in group.ways or {} do
				-- not a fault: what this stage itself does, what waits in a task.delay (that ends), handlers of the player himself
				if not string.find(way.way, "RInterfaceFixtures", 1, true) and not string.find(way.way, "replaced methods", 1, true) and not string.find(way.way, "resumes (delay)", 1, true) and not string.find(way.way, "^handler [^>]* on Player#") then
					table.insert(kept, { way = way.way, count = way.roots, example = way.examples and way.examples[1] })
				end
			end
		end
	end
	local names = {}
	for name, row in byName do
		table.insert(names, { name = name, count = row[1], bytes = row[2] })
	end
	table.sort(names, function(a, b)
		return a.bytes > b.bytes
	end)
	say("crowd", {
		many = many, seconds = os.clock(), joined = joined, left = left, sent = sent, used = used, deaths = deaths, kinds = #messages, prompts = #prompts,
		heap = { empty = empty.lua_heap_kb, early = early.lua_heap_kb, late = late.lua_heap_kb, after = after.lua_heap_kb },
		things = { empty = empty.instances_live, early = early.instances_live, late = late.instances_live, after = after.instances_live },
		perSecond = rate, time = time, loudest = { names[1], names[2], names[3] }, step = { average = if steps > 0 then sum / steps * 1000 else 0, worst = worst * 1000 }, pushed = pushed,
		grown = rows, kept = kept,
	})
	print("@done")
end

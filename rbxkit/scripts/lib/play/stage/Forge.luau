--!strict
-- THE FORGER: a player whose program sends whatever it likes. It reads the list of messages (Net.describe) and sends each one with every
-- kind of wrong value, then right values at the wrong moment: before the save is there, from far away, dead, sixty at once, without money.
-- After each message it compares what he owns. Anything gained for nothing is a fault. Sums that shrink fairly are a trade.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Values = require(script.Parent.Values)

type Message = { name: string, remote: any, answer: boolean, rate: number, burst: number, args: { any }, known: boolean, heard: boolean? }

local function describe(): ({ Message }, boolean)
	local list: { Message }, known: { [string]: boolean }, described = {}, {}, false
	local kit = ReplicatedStorage:FindFirstChild("Kit")
	local module = kit and kit:FindFirstChild("Net")
	local ok, net: any = pcall(function(): any
		return (require :: any)(module)
	end)
	if ok and type(net) == "table" and type(net.describe) == "function" then
		for _, row in net.describe() do
			if row.from == "client" then
				local remote: any = nil
				for _, item in ReplicatedStorage:GetDescendants() do
					if item.Name == row.name and (item:IsA("RemoteEvent") or item:IsA("RemoteFunction") or item:IsA("UnreliableRemoteEvent")) then
						remote = item
						break
					end
				end
				if remote then
					table.insert(list, { name = row.name, remote = remote, answer = row.answer, rate = row.rate, burst = row.burst, args = row.args, known = true })
				end
			end
		end
		described = true
		for _, row in net.describe() do
			known[row.name] = true
		end
	end
	-- remotes that the game made itself, beside Net or without it: nobody tells what they carry
	for _, item: any in ReplicatedStorage:GetDescendants() do
		if (item:IsA("RemoteEvent") or item:IsA("RemoteFunction") or item:IsA("UnreliableRemoteEvent")) and not known[item.Name] and not string.find(item.Name, "^RbxPlay") then
			table.insert(list, { name = item.Name, remote = item, answer = item:IsA("RemoteFunction"), rate = 5, burst = 5, args = { { kind = "unknown", say = "unknown" }, { kind = "unknown", say = "unknown" } }, known = false })
		end
	end
	return list, described
end

local function show(value: any): string
	local kind = typeof(value)
	if kind == "string" then
		return if #value > 24 then `"{string.sub(value, 1, 12)}..."` else string.format("%q", if utf8.len(value) then value else "?")
	elseif kind == "table" then
		return "{…}"
	elseif kind == "Instance" then
		return value.Name
	end
	return tostring(value)
end

return function(context: any, say: any, ask: any)
	local desk = ReplicatedStorage:WaitForChild("RbxPlayForge") :: RemoteFunction
	local function q(...: any): any
		return desk:InvokeServer(...)
	end
	local messages, described = describe()
	local serverSide = q("messages")
	for _, row in serverSide or {} do
		for _, message in messages do
			if message.name == row.name then
				message.heard = row.heard
			end
		end
	end
	local sent, faults, errorCount = 0, 0, 0
	local function send(message: Message, args: { any }, count: number)
		sent += 1
		if message.answer then
			task.spawn(function()
				pcall(message.remote.InvokeServer, message.remote, table.unpack(args, 1, count))
			end)
		else
			message.remote:FireServer(table.unpack(args, 1, count))
		end
	end
	local function sums(changes: { any }): (boolean, boolean, boolean, string)
		local more, less, below, words = false, false, false, {}
		for _, change in changes do
			if change.kind == "goods" then
				more = more or change.more > 0
				less = less or change.more < 0
				below = below or (type(change.new) == "number" and change.new < 0)
				table.insert(words, `{change.name} {show(change.old)} to {show(change.new)}`)
			end
		end
		return more, less, below, table.concat(words, ", ")
	end
	local function report(kind: string, state: string, message: string, words: string, more: any?)
		if state == "bad" then
			faults += 1
		end
		local row = more or {}
		row.how, row.state, row.message, row.words = kind, state, message, words
		say("forge", row)
	end
	local function words(message: Message, args: { any }, count: number): string
		local list = {}
		for i = 1, count do
			list[i] = show(args[i])
		end
		return `{message.name}({table.concat(list, ", ")})`
	end
	-- Sends once and says what came of it: "gain", "trade", "loss", "nothing"
	local function once(message: Message, args: { any }, count: number, times: number?): (string, string, { any })
		local before = q("own")
		q("errors")
		for _ = 1, times or 1 do
			send(message, args, count)
		end
		task.wait(math.max(0.12, 1.02 / message.rate))
		local changes = q("changes", before)
		local problems = q("errors")
		if #problems > 0 then
			errorCount += 1
			report("error", "bad", message.name, `The server stops with an error at {words(message, args, count)}: {string.sub(problems[1], 1, 200)}`)
		end
		local more, less, below, text = sums(changes)
		if below then
			report("negative", "bad", message.name, `After {words(message, args, count)} the player owns less than nothing: {text}`)
		end
		return if more and less then "trade" elseif more then "gain" elseif less then "loss" else "nothing", text, changes
	end

	-------------------------------------------------- before the save is there
	local early = 0
	for _, message in messages do
		local args = {}
		for i, check in message.args do
			args[i] = Values.right(check)[1]
		end
		for _ = 1, 3 do
			send(message, args, #message.args)
			early += 1
		end
	end
	local waited = 0
	while waited < 15 and ask("loaded") == false do
		waited += task.wait(0.2)
	end
	local loaded = ask("loaded")
	q("fresh")
	task.wait(0.6)
	for _, problem in q("errors") do
		report("early", "bad", "", `A message that comes before the save is there stops the server script: {string.sub(problem, 1, 200)}`)
	end
	if context.Twin ~= false then
		local extra = {}
		for _, change in q("twin") or {} do
			if change.kind == "goods" and change.more > 0 then
				table.insert(extra, `{change.name} {show(change.old)} to {show(change.new)}`)
			end
		end
		if #extra > 0 then
			report("early", "bad", "", `Messages sent before the save was there gave something that other new players do not have: {table.concat(extra, ", ")}`)
		end
	end
	say("forge", { how = "early", state = "done", count = early, waited = waited, loaded = loaded })

	-------------------------------------------------- wrong values
	for _, message in messages do
		local tried = 0
		local good = {}
		for i, check in message.args do
			good[i] = Values.right(check)[1]
		end
		for i, check in message.args do
			for _, row in Values.wrong(check) do
				local args = table.clone(good)
				args[i] = row[1]
				tried += 1
				local result, text = once(message, args, #message.args)
				if result ~= "nothing" then
					report("wrong", "bad", message.name, `{words(message, args, #message.args)}, value {i} is {row[2]}: {text}`, { gain = result })
				end
			end
		end
		local args = table.clone(good)
		for i = 1, 3 do
			args[#message.args + i] = 99
		end
		for _, count in { 0, #message.args + 3 } do
			if count ~= #message.args then
				tried += 1
				local result, text = once(message, args, count)
				if result ~= "nothing" then
					report("wrong", "bad", message.name, `{message.name} with {count} values instead of {#message.args}: {text}`, { gain = result })
				end
			end
		end
		say("forge", { how = "wrong", state = "done", message = message.name, count = tried })
	end

	-------------------------------------------------- right values, but he has nothing: every combination that means something
	local function combinations(message: Message, most: number): { { any } }
		local rows: { { any } } = { {} }
		for i, check in message.args do
			local values = Values.right(check)
			local next: { { any } } = {}
			for _, row in rows do
				for k, value in values do
					if i == 1 or k <= 1 or k == #values or #next < 12 then
						local copy = table.clone(row)
						copy[i] = value
						table.insert(next, copy)
					end
					if #next >= most then
						break
					end
				end
				if #next >= most then
					break
				end
			end
			rows = next
		end
		return rows
	end
	local free: { any }, trades: { any } = {}, {}
	local function meaning(phase: string)
		for _, message in messages do
			local tried = 0
			for _, args in combinations(message, 24) do
				tried += 1
				local result, text, changes = once(message, args, #message.args)
				local below = false
				for i = 1, #message.args do
					below = below or (type(args[i]) == "number" and args[i] < 0)
				end
				if below and result ~= "nothing" and result ~= "loss" then
					report("negative", "bad", message.name, `{words(message, args, #message.args)} works with a number below zero: {text}`)
				elseif result == "gain" then
					table.insert(free, { message = message, args = args, text = text, changes = changes, phase = phase })
				elseif result == "trade" then
					table.insert(trades, { message = message, args = args, text = text, changes = changes })
				elseif result == "loss" and phase == "rich" then
					report("loss", "look", message.name, `{words(message, args, #message.args)} takes something and gives nothing: {text}`)
				end
			end
			say("forge", { how = phase, state = "done", message = message.name, count = tried })
		end
	end
	meaning("poor")

	-- a message that gives something for nothing: once may be right (a daily gift), again at once is not
	local seen: { [string]: number } = {}
	for _, row in free do
		local message: Message = row.message
		local call = words(message, row.args, #message.args)
		seen[message.name] = (seen[message.name] or 0) + 1
		if seen[message.name] <= 3 then
			local single = 0
			for _, change in row.changes do
				if change.kind == "goods" then
					single = math.max(single, change.more)
				end
			end
			local _, _, again = once(message, row.args, #message.args, 60)
			local total = 0
			for _, change in again do
				if change.kind == "goods" then
					total = math.max(total, change.more)
				end
			end
			local allowed = single * (message.burst + message.rate + 1)
			if total > allowed * 1.01 then
				report("often", "bad", message.name, `Sixty times {call} in one moment gave {total}; at {message.rate} a second at most {allowed} were possible`)
			else
				report("free", "look", message.name, `{call} gives something without paying: {row.text}. Sent sixty times at once it gave {total} more. Right for a daily gift or a click, wrong for a reward that must be earned`)
			end
		end
	end

	-------------------------------------------------- far away and dead
	local placed: { [string]: any } = {}
	for _, row in free do
		if not placed[row.message.name] then
			placed[row.message.name] = row
		end
	end
	local function pointsAtWorld(message: Message): boolean
		for _, check in message.args do
			if check.kind == "object" or check.kind == "vector" then
				return true
			end
		end
		return false
	end
	q("far")
	task.wait(0.4)
	for _, message in messages do
		if pointsAtWorld(message) or placed[message.name] then
			for _, args in if placed[message.name] then { placed[message.name].args } else combinations(message, 10) do
				local result, text = once(message, args, #message.args)
				if result == "gain" then
					report("far", if pointsAtWorld(message) then "bad" else "look", message.name, `{words(message, args, #message.args)} works from the other end of the world: {text}`)
				end
			end
		end
	end
	local listeners = q("listeners") or { parts = {}, prompts = {} }
	local touches = 0
	for _, part in listeners.parts do
		local before = q("own")
		q("touch", part, 1)
		task.wait(0.08)
		local more, less, _, text = sums(q("changes", before))
		touches += 1
		if more and not less then
			local tag = CollectionService:GetTags(part)[1]
			report("touch", "bad", part.Name, `The server believes that a player far away touched {part.Name}{if tag then " (" .. tag .. ")" else ""}: {text}`)
			break
		end
	end
	for _, prompt in listeners.prompts do
		local before = q("own")
		q("prompt", prompt)
		task.wait(0.12)
		local more, less, _, text = sums(q("changes", before))
		touches += 1
		if more and not less then
			report("touch", "bad", prompt.Name, `The prompt "{prompt.ActionText}" works for a player who is far away: {text}`)
		end
	end
	say("forge", { how = "far", state = "done", count = touches })

	-------------------------------------------------- the same thing twice, standing beside it
	for i, part in listeners.parts do
		if i > 4 or not part:IsDescendantOf(workspace) then
			break
		end
		ask("put", part.Position + Vector3.new(0, 3, 0))
		task.wait(0.6)
		q("touch", part, 1) -- once is honest: he stands in it
		task.wait(0.3)
		local before = q("own")
		q("touch", part, 30)
		task.wait(0.15)
		local more, less, _, text = sums(q("changes", before))
		if more and not less then
			report("twice", "bad", part.Name, `Thirty touches of {part.Name} in one moment pay again: {text}`)
			break
		end
	end

	-------------------------------------------------- with a full purse
	local rich = q("rich")
	if rich then
		say("forge", { how = "purse", state = "done", words = table.concat(rich, ", ") })
		task.wait(0.2)
		free, trades = {}, {}
		meaning("rich")
		for _, row in free do
			local message: Message = row.message
			report("price", "bad", message.name, `{words(message, row.args, #message.args)} gives goods and takes no money although the purse is full: {row.text}`)
		end
		-- the same trade again: he has it already, so nothing may be taken
		local tried: { [string]: number } = {}
		for _, row in table.clone(trades) do
			local message: Message = row.message
			tried[message.name] = (tried[message.name] or 0) + 1
			if tried[message.name] <= 2 then
				local result, text = once(message, row.args, #message.args)
				if result == "loss" then
					report("loss", "look", message.name, `{words(message, row.args, #message.args)} a second time takes the price again and gives nothing: {text}`)
				end
			end
		end
		-- ten at once must cost ten times as much as one
		local done: { [string]: boolean } = {}
		for _, row in trades do
			local message: Message = row.message
			if not done[message.name] then
				done[message.name] = true
				q("rich")
				task.wait(1.1)
				local _, _, changes = once(message, row.args, #message.args, message.burst)
				local function price(list: { any }): (number, number)
					local paid, got = 0, 0
					for _, change in list do
						if change.kind == "goods" and type(change.new) == "number" and change.more < 0 then
							paid += -change.more
						elseif change.kind == "goods" and change.more > 0 then
							got += change.more
						end
					end
					return paid, got
				end
				local paid, got = price(row.changes)
				local paidMany, gotMany = price(changes)
				if gotMany > 0 and got > 0 and paidMany / gotMany < paid / got * 0.98 then
					report("price", "bad", message.name, `{message.burst} times {words(message, row.args, #message.args)} at once: {gotMany} for {paidMany}, one alone is {got} for {paid}`)
				end
			end
		end
	end
	say("forge", { how = "control", state = "done", count = #trades, words = if #trades > 0 then `{words(trades[1].message, trades[1].args, #trades[1].message.args)}: {trades[1].text}` else "" })

	-------------------------------------------------- dead
	q("far")
	ask("health", 0)
	task.wait(0.15)
	for _, message in messages do
		if pointsAtWorld(message) or placed[message.name] then
			local args = if placed[message.name] then placed[message.name].args else combinations(message, 1)[1]
			local result, text = once(message, args, #message.args)
			if result == "gain" then
				report("dead", if pointsAtWorld(message) then "bad" else "look", message.name, `A dead player gets something from {words(message, args, #message.args)}: {text}`)
			end
		end
	end
	local unknown = {}
	for _, message in messages do
		if not message.known then
			table.insert(unknown, message.name)
		end
	end
	say("forge", { how = "end", state = "done", unknown = unknown, sent = sent, faults = faults, errors = errorCount, described = described, messages = #messages, rich = rich ~= nil })
	task.wait(0.2)
	print("@done")
end

--!strict
-- THE HANDS: uses every ability of the game as somebody would who wants to know. First without what it needs, a hundred times; then rightly;
-- then again too early; then hammered. The second player stands beside and writes down what he sees and when.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

return function(context: any, say: any)
	local player = Players.LocalPlayer
	local began = os.clock()
	local long = context.Length or 70
	if player.Name ~= context.Hands then
		-- the second player: only what his own screen shows counts
		local kit = ReplicatedStorage:FindFirstChild("Kit")
		local module = kit and kit:FindFirstChild("Client") and (kit :: any).Client:FindFirstChild("Abilities")
		local ok = pcall(function()
			(require :: any)(module).watch(function(row: any, mine: boolean)
				if not mine and typeof(row.who) == "Instance" and row.who:IsA("Player") then
					say("ability", { how = "saw", id = row.id, what = row.what, at = workspace:GetServerTimeNow(), begun = row.at })
				end
			end)
		end)
		say("ability", { how = "eyes", ready = ok })
		return
	end
	local desk = ReplicatedStorage:WaitForChild("RbxPlayAbilities") :: RemoteFunction
	local function q(question: string, a: any?): any
		return desk:InvokeServer(question, a)
	end
	local list = q("list")
	while #list == 0 and os.clock() - began < 12 do
		task.wait(0.5)
		list = q("list")
	end
	local folder = ReplicatedStorage:FindFirstChild("KitAbilities")
	local remote = folder and folder:FindFirstChild("kitAbility") :: RemoteEvent?
	if #list == 0 or not remote then
		say("ability", { how = "none" })
		print("@done")
		return
	end
	task.wait(1.5)
	local function press(id: string, down: boolean)
		remote:FireServer(id, down)
	end
	local function goes(rows: { any }, id: string): (number, any?, any?)
		local count, sign, go = 0, nil :: any, nil :: any
		for _, row in rows do
			if row.who == player.Name and row.id == id then
				if row.name == "sign" then
					sign = sign or row
				elseif row.name == "go" then
					count += 1
					go = go or row
				end
			end
		end
		return count, sign, go
	end
	local function since(from: number): { any }
		return q("log", from + 1)
	end
	local function problems(id: string)
		for _, text in q("errors") do
			say("ability", { how = "error", id = id, words = string.sub(text, 1, 240) })
		end
	end
	-- presses it as a hand would and waits until it has happened
	local function use(one: any): (any?, any?)
		local time, from = one.time, q("count")
		press(one.id, true)
		if time["until"] == "let go" then
			task.wait(time.tell + 0.4)
			press(one.id, false)
		elseif time.hold then
			task.wait(time.hold.least + 0.12)
			press(one.id, false)
		end
		local waited = 0
		while waited < time.tell + 1 do
			waited += task.wait(0.05)
			local _, sign, go = goes(since(from), one.id)
			if go then
				return sign, go
			end
		end
		return nil, nil
	end

	-- without what it needs
	local done: { [string]: number } = {}
	for _, one in list do
		done[one.id] = 0
		local answer = q("may", one.id)
		if not answer[1] then
			local from = q("count")
			q("own")
			for index = 1, 100 do
				press(one.id, index % 2 == 1)
				if index % 25 == 0 then
					task.wait(0.15)
				end
			end
			task.wait(one.time.tell + 0.6)
			local rows = since(from)
			local why = ""
			for _, row in rows do
				if row.name == "no" and row.id == one.id then
					why = row.why or why
				end
			end
			say("ability", { how = "without", id = one.id, count = (goes(rows, one.id)), why = why, gain = q("gain") })
			problems(one.id)
			task.wait(0.8)
		end
	end

	-- rightly: where he stands, then with the help of the other abilities, then from place to place
	local function right(one: any): boolean
		q("beside")
		task.wait(0.4)
		if not q("may", one.id)[1] then
			return false -- the second player pushed him away, or the moment is over
		end
		local sign, go = use(one)
		problems(one.id)
		if not go then
			return false
		end
		done[one.id] += 1
		if done[one.id] == 1 then
			-- again at once, all through its rest: a second one before its time is a fault, however it came about
			local time, from = one.time, q("count")
			local due = go.at + (if time["until"] == "let go" then 0 else time.active) + time.rest + time.again + time.tell
			for _ = 1, 12 do
				press(one.id, true)
				task.wait(0.05)
				press(one.id, false)
				task.wait(0.05)
				if workspace:GetServerTimeNow() > due - time.tell then
					break
				end
			end
			task.wait(0.2)
			local early = 0
			for _, row in since(from) do
				if row.who == player.Name and row.id == one.id and row.name == "go" and row.at < due - 0.03 then
					early += 1
				end
			end
			say("ability", { how = "right", id = one.id, sign = sign and sign.at, go = go.at, hits = go.hits, early = early })
			task.wait(time.active + time.rest + time.again + 0.3)
			-- hammered: more than the clock allows never comes, whatever a program sends
			if q("may", one.id)[1] and os.clock() - began < long - 12 and time.again < 8 then
				from = q("count")
				local start = workspace:GetServerTimeNow()
				for index = 1, 100 do
					press(one.id, index % 3 ~= 0)
					task.wait(0.025)
				end
				task.wait(0.2)
				local took = workspace:GetServerTimeNow() - start
				say("ability", { how = "hammer", id = one.id, count = (goes(since(from), one.id)), most = math.floor(took / math.max(0.03, time.tell + time.rest + time.again)) + 2 })
				problems(one.id)
			end
			press(one.id, false)
			task.wait(time.active + time.rest + time.again + 0.3)
		end
		return true
	end
	local function open(): any?
		for _, one in list do
			if done[one.id] == 0 then
				return one
			end
		end
		return nil
	end
	local idle = 0
	while open() and idle < 2 and os.clock() - began < long do
		local moved = false
		for _, one in list do
			if done[one.id] == 0 and q("may", one.id)[1] and right(one) then
				moved = true
			end
		end
		if not moved then
			for _, one in list do
				if done[one.id] < 4 and os.clock() - began < long and q("find", one.id) and right(one) then
					moved = true
					break -- perhaps the next one works now
				end
			end
		end
		idle = if moved then 0 else idle + 1
	end
	for _, one in list do
		if done[one.id] == 0 then
			say("ability", { how = "never", id = one.id, why = q("may", one.id)[2], late = os.clock() - began >= long })
		end
	end
	local names = {}
	for _, one in list do
		names[one.id] = one.name
	end
	say("ability", { how = "end", names = names })
	task.wait(0.3)
	print("@done")
end

--!nonstrict
-- Rounds: thousands of them with people coming, leaving and falling; maps that break the contract; fair hidden roles.
local Lab = require("./lab")
local Things = require("./lab/things")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame
local KIT = "@game/ServerScriptService/Kit/"

local function part(server, name, parent, tag, at, size, anchored)
	local made = Things.new(server, "Part")
	made.Name, made.Anchored, made.Size, made.CFrame = name, anchored ~= false, size or Vector3.new(4, 1, 4), CFrame.new(at or Vector3.new())
	if tag then made:AddTag(tag) end
	made.Parent = parent
	return made
end

local function map(server, folder, name, spawns, extra)
	local model = Things.new(server, "Folder")
	model.Name = name
	if extra ~= "no title" then model:SetAttribute("Title", "The " .. name) end
	for index = 1, spawns do part(server, "Mark", model, "Spawn", Vector3.new(500 + index * 5, 10, 0)) end
	part(server, "Field", model, nil, Vector3.new(520, 10, 0), Vector3.new(200, 100, 200))
	if extra == "loose" then part(server, "Barrel", model, nil, Vector3.new(500, 20, 0), nil, false) end
	if extra == "script" then local s = Things.new(server, "Script") s.Parent = model end
	model.Parent = folder
	return model
end

Lab.suite("rounds", function(check, planted)
	-- 1. the machine alone
	local world = Lab.world({ frame = 1 / 15 })
	local s = world:server()
	local RoundMachine = s.require(KIT .. "RoundMachine")
	math.randomseed(7)
	local rounds, faults, whys = 0, {}, {}
	local function fault(text) faults[text] = (faults[text] or 0) + 1 end
	for game = 1, if planted then 30 else 300 do
		local rules = { lobby = math.random(1, 20), vote = if math.random() < 0.5 then 12 else nil, prepare = 5, play = math.random(20, 180), result = 8, least = math.random(1, 3), late = if math.random() < 0.5 then 10 else 0, last = math.random() < 0.5 }
		local machine = RoundMachine.new(rules)
		local here, now, since, before = {}, 0, 0, "Waiting"
		local open, loading, overs = false, nil, {}
		for _ = 1, 1500 do
			now += 0.5 + math.random()
			local dice = math.random()
			if dice < 0.06 and #here < 12 then table.insert(here, { id = math.random(1, 1e9) })
			elseif dice < 0.1 and #here > 0 then machine:gone(table.remove(here, math.random(1, #here)))
			elseif dice < 0.16 and #here > 0 then machine:out(here[math.random(1, #here)])
			elseif dice < 0.17 then machine:finish("goal", { here[1] }) end
			if loading and now > loading.at then machine:loaded(loading.ok) loading = nil end
			for _, effect in machine:step(now, here) do
				if effect.kind == "load" then
					local fate = math.random()
					loading = if fate < 0.1 then nil else { at = now + math.random() * 4, ok = fate > 0.2 }
				elseif effect.kind == "begin" then
					if open then fault("begins twice") end
					open = true rounds += 1
					if #here < rules.least then fault("begins with too few") end
				elseif effect.kind == "over" then
					if not open then fault("over without a beginning") end
					open = false
					if overs[machine.number] then fault("paid twice") end
					overs[machine.number] = true
					whys[machine.why] = (whys[machine.why] or 0) + 1
					if machine.why == "last" and #machine.winners ~= 1 then fault("no winner") end
				elseif effect.kind == "clean" then
					if open then fault("cleaned while playing") end
				end
			end
			if machine.phase ~= before then before, since = machine.phase, now end
			local limit = ({ Waiting = math.huge, Lobby = rules.lobby, Vote = 12, Prepare = 40, Playing = rules.play, Result = 8 })[machine.phase]
			if now - since > limit + 3 then fault("stuck in " .. machine.phase) end
			if machine.phase == "Waiting" and #here >= rules.least and now - since > 3 then fault("waits although enough are here") end
		end
	end
	local words = {}
	for text, count in faults do table.insert(words, `{text} {count}`) end
	check(`{rounds} random rounds without a fault {table.concat(words, ", ")}`, rounds > (if planted then 100 else 1000) and next(faults) == nil)
	check("they end in every way", (whys.time or 0) > 0 and (whys.goal or 0) > 0 and (whys.last or 0) > 0 and (whys.empty or 0) + (whys.nobody or 0) > 0)

	-- 2. maps
	local storage = s:service("ServerStorage")
	local folder = Things.new(s, "Folder")
	folder.Name, folder.Parent = "Maps", storage
	map(s, folder, "docks", 13) map(s, folder, "castle", 13) map(s, folder, "mine", 13)
	map(s, folder, "tiny", 3) map(s, folder, "wild", 13, "loose") map(s, folder, "nameless", 13, "no title") map(s, folder, "trap", 13, "script")
	local Maps = s.require(KIT .. "Maps")
	Maps.start({ players = 12 })
	check("maps that break the contract are left out, the others stay", #Maps.choices(10) == 3)
	check("and the maker reads why", string.find(s:loud("warn"), `"tiny" is left out: 3 parts with the tag Spawn for 12 players`, 1, true) ~= nil and string.find(s:loud("warn"), "not anchored", 1, true) ~= nil and string.find(s:loud("warn"), "a script inside the map", 1, true) ~= nil and string.find(s:loud("warn"), "Title is missing", 1, true) ~= nil)
	local loaded = s:go(function() return Maps.loadAsync("docks") end)
	check("a map loads as a whole and is thrown away as a whole", loaded and #loaded:GetChildren() == 14 and #Maps.spawns() == 13 and (function() Maps.clear() return s:service("Workspace"):FindFirstChild("Map") == nil end)())
	local again = 0
	for _ = 1, 50 do if table.find(Maps.choices(2), "docks") then again += 1 end end
	check("the last map does not come again at once", again == 0)

	-- 3. a game with maps and three players
	local PlayerData, Rounds = s.require(KIT .. "PlayerData"), s.require(KIT .. "Rounds")
	local begun, over, alive = {}, {}, 0
	local breaks = false
	PlayerData.start({ store = "Players", template = { coins = 0, waited = 0 } })
	Rounds.start({
		lobby = 5, vote = 4, prepare = 2, play = 30, result = 3, least = 1, late = 5, last = true,
		begin = function(round)
			table.insert(begun, round)
			round.trove:Add(function() round.cleaned = true end)
			if breaks then error("typing mistake") end
			while true do s.task.wait(0.5) alive += 1 end
		end,
		over = function(round, why, winners) table.insert(over, { number = round.number, why = why, winners = winners, players = #round.players }) end,
	})
	local lobbyMark = part(s, "Lobby", s:service("Workspace"), "Spawn", Vector3.new(0, 0, 0))
	local board = s:service("ReplicatedStorage"):FindFirstChild("State"):FindFirstChild("Round")
	world:run(3)
	check("nobody there: it waits", board:GetAttribute("Phase") == "Waiting" and board:GetAttribute("EndsAt") == 0)
	local ann = s:join(1, "Ann")
	world:run(1)
	local ends = board:GetAttribute("EndsAt")
	check("one player is enough, and the end is a moment in time", board:GetAttribute("Phase") == "Lobby" and ends > world.epoch + world.clock.now and ends < world.epoch + world.clock.now + 6)
	local bob = s:join(2, "Bob")
	local loading = s:join(3, "Lou", { presence = "Loading" })
	world:run(5)
	check("then a vote between maps", board:GetAttribute("Phase") == "Vote" and #string.split(board:GetAttribute("Choices"), ",") >= 2)
	local wish = string.split(board:GetAttribute("Choices"), ",")[2]
	Rounds.vote(ann, wish) Rounds.vote(bob, wish) Rounds.vote(bob, "no such map")
	check("votes are counted", string.split(board:GetAttribute("Votes"), ",")[2] == "2")
	world:run(4 + 2.5)
	check("the chosen map is played", board:GetAttribute("Phase") == "Playing" and board:GetAttribute("Map") == wish and s:service("Workspace"):FindFirstChild("Map") ~= nil)
	check("players stand on the map, somebody whose advert still runs does not play", ann.Character:GetPivot().Position.X > 490 and #begun[1].players == 2 and not Rounds.isIn(loading) and loading:GetAttribute("InRound") == false)
	loading.Presence = Things.playing
	world:run(1)
	check("he may join in during the first seconds", Rounds.isIn(loading))
	world:run(6)
	local late = s:join(4, "Lil")
	world:run(1)
	check("who comes later watches", not Rounds.isIn(late))
	bob.Character.Humanoid.Health = 0
	world:run(0.5)
	check("who falls is out, the round goes on", not Rounds.isIn(bob) and board:GetAttribute("Phase") == "Playing" and board:GetAttribute("Alive") == 2)
	s:leave(loading)
	world:run(0.5)
	check("the last one standing wins", over[1] and over[1].why == "last" and over[1].winners[1] == ann and board:GetAttribute("Winners") == "Ann")
	local count = alive
	world:run(2)
	check("the thread of the round has ended with it", alive == count)
	world:run(2)
	check("afterwards the map is gone, connections are cut, players are back", s:service("Workspace"):FindFirstChild("Map") == nil and begun[1].cleaned and ann.Character:GetPivot().Position.X < 10)
	breaks = true
	world:run(12)
	check("an error in the game ends the round, not the server", string.find(s:loud("error"), "typing mistake", 1, true) ~= nil and over[2] and over[2].why == "error")
	breaks = false
	world:run(140)
	check(`it goes on round after round ({#over}), each paid once`, #over >= 4 and (function() for index, entry in over do if entry.number ~= index then return false end end return true end)())
	for _, player in s:service("Players"):GetPlayers() do s:leave(player) end
	world:run(45)
	check("when all have left it waits again", board:GetAttribute("Phase") == "Waiting")

	-- the sign that the film is over never comes
	local forgotten = s:join(8, "Fil", { presence = "Loading" })
	world:run(50)
	local before = s.require(KIT .. "Arrivals").here(forgotten)
	world:run(15)
	check("after a minute he counts as here without any sign", not before and s.require(KIT .. "Arrivals").here(forgotten))
	local walks = s:join(9, "Wal", { presence = "Loading" })
	walks.Character.Humanoid.MoveDirection = Vector3.new(0, 0, -1)
	world:run(0.5)
	check("and whoever walks is here at once", s.require(KIT .. "Arrivals").here(walks))
	s:leave(forgotten) s:leave(walks)

	-- 4. hidden roles
	local Net = s.require("@game/ReplicatedStorage/Kit/Net")
	local Messages = Net.define({ role = { from = "server", args = { Net.id(24), Net.list(Net.object("Player"), 20) } } })
	local Roles = s.require(KIT .. "Roles")
	Roles.start({ message = Messages.role })
	local people = {}
	for id = 11, 20 do table.insert(people, s:join(id, "P" .. id)) end
	world:run(2)
	local waited, longest, counts = {}, 0, {}
	for _ = 1, if planted then 60 else 1000 do
		local roles = Roles.deal(people, { { id = "hunter", per = 6 } }, "runner")
		local hunters = 0
		for _, player in people do
			if roles[player] == "hunter" then hunters += 1 counts[player.Name] = (counts[player.Name] or 0) + 1 waited[player] = 0
			else waited[player] = (waited[player] or 0) + 1 longest = math.max(longest, waited[player]) end
		end
		if hunters ~= 2 then fault("hunters " .. hunters) end
	end
	check(`among ten players nobody waits longer than five rounds for the role ({longest})`, longest <= 5 and next(faults) == nil)
	check("the number is saved", PlayerData.get(people[1]).waited ~= nil and PlayerData.get(people[1]).waited <= 5)
	Roles.tell(people[1], Roles.of(people[1]), {})
	check("a role is told to this player only", #s:got(people[1], "role") == 1 and #s:got(people[2], "role") == 0 and people[1]:GetAttribute("Role") == nil)
	check("alone nobody hunts himself, two are one against one", (function()
		local alone = Roles.deal({ people[1] }, { { id = "hunter", per = 6 }, { id = "judge", count = 1 } }, "runner")
		local two = Roles.deal({ people[1], people[2] }, { { id = "hunter", count = 3 } }, "runner")
		return alone[people[1]] ~= nil and (two[people[1]] == "hunter") ~= (two[people[2]] == "hunter")
	end)())
	s:die()
end, {
	{ "a round has no end", "RoundMachine", "elseif now >= self.endsAt then\n\t\t\treturn \"time\", {}", "elseif false then" },
	{ "a map that never loads stops everything", "RoundMachine", " or (not ready and now >= givenUpAt)", "" },
	{ "nobody notices that all have left", "RoundMachine", "elseif people == 0 then\n\t\t\treturn \"empty\", {}\n\t\telseif left == 0 then\n\t\t\treturn \"nobody\", {}", "" },
	{ "the round is paid at every look", "RoundMachine", "go(\"Result\", now, rules.result)", "" },
	{ "it begins with too few", "RoundMachine", "if count < rules.least or (not ready", "if (not ready" },
	{ "late guests always get in", "RoundMachine", "if now - began <= (rules.late or 0) then", "if true then" },
	{ "a player who left still counts", "Rounds", "machine:gone(player)", "" },
	{ "an error in the game stops the rounds", "Rounds", "machine:finish(\"error\")", "s = nil + 1" },
	{ "the thread of a round lives on", "Rounds", "pcall(task.cancel, thread)", "" },
	{ "nothing is cleaned up", "Rounds", "round.trove:Destroy()", "" },
	{ "a film that never ends stops the player for ever", "Arrivals", "and os.clock() - began < FILM do", "do" },
	{ "adverts are not waited for", "Rounds", "Arrivals.here(player) and", "" },
	{ "maps are not checked", "Maps", "if #problems > 0 then", "if false then" },
	{ "waiting does not help to get a role", "Roles", "return if a.waited == b.waited then a.lot < b.lot else a.waited > b.waited", "return a.lot < b.lot" },
})

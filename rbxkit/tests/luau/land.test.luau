--!nonstrict
-- Things that stand in the world: plots, areas, touched parts, checkpoints, teams, bots and their ways, shops, the start.
local Lab = require("./lab")
local Things = require("./lab/things")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame
local KIT = "@game/ServerScriptService/Kit/"
local TEMPLATE = { coins = 0, items = {}, land = {}, checkpoint = 0, speed = 0, waited = 0 }

local function part(server, tag, place, size, attributes, parent)
	local made = Things.new(server, "Part")
	made.Name, made.Size, made.CFrame, made.Anchored = tag, size or Vector3.new(4, 1, 4), if typeof(place) == "Vector3" then CFrame.new(place) else place, true
	made:AddTag(tag)
	for name, value in attributes or {} do made:SetAttribute(name, value) end
	made.Parent = parent or server:service("Workspace")
	server.clock:settle() -- whoever waits for this tag has heard of it
	return made
end

local function start(world, how)
	local s = world:server(how)
	function s.kit(name) return s.require(KIT .. name) end
	s.data = s.kit("PlayerData")
	s.data.start({ store = "Players", template = TEMPLATE })
	function s.visit(id, name, settings)
		local player = s:join(id, name, settings)
		s:go(function() s.data.readyAsync(player) end)
		return player
	end
	function s.of(player) return s.data.get(player) end
	return s
end

Lab.suite("land", function(check, planted)
	local world = Lab.world({ frame = 1 / 30 })
	local s = start(world)
	local only = planted and planted[2]
	local ann = s.visit(1, "Ann", { place = Vector3.new(0, 3, 0) })
	local bob = s.visit(2, "Bob", { place = Vector3.new(200, 3, 0) })

	-- rules of a grid
	local THINGS = { wall = { cells = { 1, 1 } }, bed = { cells = { 2, 3 }, most = 1 }, rug = { cells = { 4, 2 } } }
	local Rules = s.require("@game/ReplicatedStorage/Kit/PlotRules")
	local SIZE = { 20, 16 }
	local faults, placed = 0, 0
	for _ = 1, if planted then 20 else 60 do
		local land, used = {}, {}
		for step = 1, 80 do
			local id = ({ "wall", "bed", "rug" })[math.random(1, 3)]
			local spot = { id = id, x = math.random(-1, 21), z = math.random(-1, 17), turn = math.random(0, 3) }
			local wide, deep = THINGS[id].cells[1], THINGS[id].cells[2]
			if spot.turn % 2 == 1 then wide, deep = deep, wide end
			local free = true
			for x = spot.x, spot.x + wide - 1 do for z = spot.z, spot.z + deep - 1 do if x < 1 or z < 1 or x > 20 or z > 16 or used[x * 100 + z] then free = false end end end
			local beds = 0
			for _, other in land do if other.id == "bed" then beds += 1 end end
			local fits = Rules.fits(THINGS, land, SIZE, spot, 300)
			if fits ~= (free and (id ~= "bed" or beds == 0)) then faults += 1 end
			if fits then
				placed += 1
				land["k" .. step] = spot
				for x = spot.x, spot.x + wide - 1 do for z = spot.z, spot.z + deep - 1 do used[x * 100 + z] = true end end
			end
		end
	end
	check(`{placed} things on 60 plots stand exactly where there is room ({faults} wrong)`, faults == 0 and placed > 100)
	local floor = CFrame.new(100, 10, -50) * CFrame.Angles(0, 1.1, 0)
	local wrong = 0
	for _ = 1, 200 do
		local id = ({ "wall", "bed", "rug" })[math.random(1, 3)]
		local spot = { id = id, x = math.random(1, 16), z = math.random(1, 12), turn = math.random(0, 3) }
		local frame = Rules.frame(floor, Vector3.new(80, 2, 64), 4, spot, THINGS[id])
		local x, z = Rules.square(floor, Vector3.new(80, 2, 64), 4, frame.Position, THINGS[id], spot.turn)
		if x ~= spot.x or z ~= spot.z or math.abs(frame.Position.Y - 11) > 1e-3 then wrong += 1 end
	end
	check("the shadow under the finger and the thing on the ground agree, also on a turned plot", wrong == 0)
	check("nonsense has no place", not Rules.fits(THINGS, {}, SIZE, { id = "tank", x = 1, z = 1, turn = 0 }, 9) and not Rules.fits(THINGS, {}, SIZE, { id = "wall", x = 1.5, z = 1, turn = 0 }, 9) and not Rules.fits(THINGS, {}, SIZE, { id = "wall", x = 0 / 0, z = 1, turn = 0 }, 9) and not Rules.fits(THINGS, {}, SIZE, { id = "wall", x = 1, z = 1, turn = 7 }, 9))

	-- plots
	local first = part(s, "Plot", Vector3.new(0, 0, 0), Vector3.new(80, 2, 64), { Order = 1 })
	local second = part(s, "Plot", CFrame.new(200, 0, 0) * CFrame.Angles(0, math.pi / 2, 0), Vector3.new(80, 2, 64), { Order = 2 })
	local Plots = s.kit("Plots")
	local function make(id)
		if id == "rug" then error("no such picture") end
		local model = Things.new(s, "Model")
		model.Name = id
		local body = Things.new(s, "Part")
		body.Size, body.CFrame, body.Parent = Vector3.new(4, 8, 4), CFrame.new(0, 4, 0), model
		model.WorldPivot = CFrame.new()
		return model
	end
	local claimed = {}
	Plots.start({ things = THINGS, grid = 4, most = 5, make = make, claimed = function(player) table.insert(claimed, player.Name) end })
	world:run(0.5)
	if Plots.floor(ann) == second then first, second = second, first end -- nobody knows who is first
	check("everybody gets land", #claimed == 2 and Plots.floor(ann) == first and Plots.floor(bob) == second and first:GetAttribute("OwnerName") == "Ann" and bob:GetAttribute("Plot") == second:GetAttribute("Order"))
	local function go(player, place) player.Character:PivotTo(CFrame.new(place.Position + Vector3.new(0, 3, 0))) end
	go(ann, first) go(bob, second)
	local ok, key = Plots.place(ann, { id = "wall", x = 2, z = 3, turn = 0, price = 0, note = "from a cheater" }, function(data) data.coins += 1 end)
	check("a thing stands and is saved, and nothing else of the message", ok and s.of(ann).land[key].x == 2 and s.of(ann).land[key].note == nil and s.of(ann).coins == 1 and #first.Built:GetChildren() == 1)
	local no, say = Plots.place(ann, { id = "wall", x = 2, z = 3, turn = 0 }, function(data) data.coins += 100 end)
	check("not where something stands; then nothing is paid", not no and say == "Something stands here already." and s.of(ann).coins == 1)
	no, say = Plots.place(ann, { id = "bed", x = 5, z = 5, turn = 1 }, function(data) data.coins -= 50 return false, "You have none left." end)
	check("who cannot pay places nothing", not no and say == "You have none left." and s.of(ann).coins == 1 and #first.Built:GetChildren() == 1)
	go(bob, first)
	check("nobody builds from far away", not Plots.place(bob, { id = "wall", x = 1, z = 1, turn = 0 }))
	go(bob, second)
	local _, bed = Plots.place(ann, { id = "bed", x = 5, z = 5, turn = 1 })
	check("things can be moved, not onto each other", Plots.move(ann, bed, 6, 5, 0) and not Plots.move(ann, bed, 1, 2, 0) and s.of(ann).land[bed].x == 6 and not Plots.move(bob, bed, 1, 1, 0))
	check("the wrong player removes nothing", not Plots.remove(bob, bed) and s.of(ann).land[bed] ~= nil)
	no = Plots.remove(ann, bed, function() return false end)
	check("with a full bag the thing stays", not no and s.of(ann).land[bed] ~= nil and #first.Built:GetChildren() == 2)
	for index = 1, 5 do Plots.place(ann, { id = "wall", x = index, z = 10, turn = 0 }) end
	check("the land has a limit", (function() local count = 0 for _ in s.of(ann).land do count += 1 end return count == 5 end)() and #first.Built:GetChildren() == 5)
	check("whose land is this", Plots.owner(first.Position + Vector3.new(10, 5, 5)) == ann and Plots.owner(second.Position + Vector3.new(20, 5, 30)) == bob and Plots.owner(Vector3.new(100, 0, 0)) == nil)
	s.data.update(bob, function(data) data.land.a = { id = "wall", x = 1, z = 1, turn = 0 } data.land.b = { id = "lamp of tomorrow", x = 1, z = 2, turn = 0 } data.land.c = { id = "rug", x = 5, z = 5, turn = 0 } end)
	s:leave(ann) s:leave(bob)
	world:run(3)
	check("who leaves frees his land", first:GetAttribute("Owner") == nil and first:FindFirstChild("Built") == nil)
	first:SetAttribute("Order", 1) second:SetAttribute("Order", 2) -- the free plot with the lowest number comes first
	bob = s.visit(2, "Bob")
	world:run(0.3)
	ann = s.visit(1, "Ann")
	world:run(0.3)
	local built = second.Built:GetChildren()
	check("everything comes back, also on another, turned plot", Plots.floor(ann) == second and #built == 5 and (function()
		for _, model in built do
			local spot = s.of(ann).land[model:GetAttribute("Key")]
			if (model:GetPivot().Position - Rules.frame(second.CFrame, second.Size, 4, spot, THINGS[spot.id]).Position).Magnitude > 0.01 then return false end
		end
		return true
	end)())
	check("unknown and broken things are kept, not shown, and stop nobody", #first.Built:GetChildren() == 1 and s.of(bob).land.b ~= nil and s.of(bob).land.c ~= nil and string.find(s:loud("warn"), `"rug" could not be made`, 1, true) ~= nil)
	first.CFrame, second.CFrame = CFrame.new(9000, 0, 0), CFrame.new(9500, 0, 0) -- out of the way

	-- areas
	local Zones, entered = s.kit("Zones"), {}
	part(s, "Zone", CFrame.new(500, 5, 0) * CFrame.Angles(0, math.pi / 4, 0), Vector3.new(40, 20, 10), { Name = "forest" })
	part(s, "Zone", CFrame.new(500, 5, 0), Vector3.new(6, 20, 6), { Name = "shop" })
	Zones.onEnter("shop", function(player) table.insert(entered, "+" .. player.Name) end)
	Zones.onLeave("shop", function(player) table.insert(entered, "-" .. player.Name) end)
	Zones.start()
	ann.Character:PivotTo(CFrame.new(500, 3, 0)) world:run(0.5)
	check("who stands in two areas has the smaller one on his sign", Zones.isIn(ann, "forest") and Zones.isIn(ann, "shop") and ann:GetAttribute("Zone") == "shop" and #Zones.players("forest") == 1)
	ann.Character:PivotTo(CFrame.new(512, 3, -12)) world:run(0.5)
	check("a turned area is a turned area", Zones.isIn(ann, "forest") and not Zones.isIn(ann, "shop") and ann:GetAttribute("Zone") == "forest")
	ann.Character:PivotTo(CFrame.new(512, 3, 12)) world:run(0.5)
	check("outside is outside, and each door is told once", not Zones.isIn(ann, "forest") and ann:GetAttribute("Zone") == nil and table.concat(entered, " ") == "+Ann -Ann")

	-- touched parts
	local Touch, coins = s.kit("Touch"), 0
	local coin = part(s, "Coin", Vector3.new(700, 3, 0), Vector3.new(2, 2, 2), { Value = 5 })
	Touch.on("Coin", { again = 5 }, function(_, one) coins += one:GetAttribute("Value") end)
	local function touch(player, thing) thing.Touched:Fire(player.Character.HumanoidRootPart) world:run(0.05) end
	touch(ann, coin)
	check("a coin is not collected from far away, whatever the device says", coins == 0)
	ann.Character:PivotTo(CFrame.new(702, 3, 0))
	for _ = 1, 5 do touch(ann, coin) end
	check("near it counts once", coins == 5)
	world:run(5.2) touch(ann, coin)
	check("and later again", coins == 10)
	local big = part(s, "Coin", Vector3.new(900, 0, 0), Vector3.new(200, 1, 200), { Value = 1 })
	ann.Character:PivotTo(CFrame.new(990, 3, 90)) touch(ann, big)
	check("at a large part the nearest point counts, not the middle", coins == 11)
	Touch.traps()
	local lava = part(s, "Kill", Vector3.new(700, 0, 50))
	ann.Character:PivotTo(CFrame.new(700, 3, 50)) touch(ann, lava)
	check("a trap is the end", ann.Character.Humanoid.Health == 0)
	coin:Destroy()

	-- checkpoints
	local Checkpoints, reached = s.kit("Checkpoints"), {}
	local marks = {}
	for order = 1, 4 do marks[order] = part(s, "Checkpoint", Vector3.new(1000 + order * 30, order * 10, 0), nil, { Order = order }) end
	Checkpoints.start({ save = true })
	Checkpoints.onReached(function(player, order, last) table.insert(reached, `{order}{if last then "!" else ""}`) end)
	s:appear(ann, Vector3.new(1120, 43, 0)) touch(ann, marks[4])
	check("the last one first does not count", Checkpoints.of(ann) == 0)
	for order = 1, 3 do ann.Character:PivotTo(marks[order].CFrame + Vector3.new(0, 3, 0)) world:run(0.1) touch(ann, marks[order]) end
	ann.Character:PivotTo(marks[1].CFrame + Vector3.new(0, 3, 0)) world:run(0.6) touch(ann, marks[1])
	check(`one after the other does, and nobody falls back ({table.concat(reached, " ")})`, table.concat(reached, " ") == "1 2 3" and Checkpoints.of(ann) == 3 and ann:GetAttribute("Checkpoint") == 3)
	s:appear(ann, Vector3.new(0, 3, 0)) world:run(0.3)
	check("a new figure stands at the last one", (ann.Character:GetPivot().Position - marks[3].Position).Magnitude < 5)
	s:leave(ann) world:run(3)
	ann = s.visit(1, "Ann") world:run(0.3)
	check("also at the next visit", Checkpoints.of(ann) == 3 and (ann.Character:GetPivot().Position - marks[3].Position).Magnitude < 5)
	touch(ann, marks[3]) ann.Character:PivotTo(marks[4].CFrame + Vector3.new(0, 3, 0)) touch(ann, marks[4])
	check("the end is told", reached[#reached] == "4!")

	-- teams
	local Teams = s.kit("Teams")
	Teams.start({ { id = "Red", color = "Bright red" }, { id = "Blue", color = "Bright blue" }, { id = "Green", color = "Bright green" } })
	local crowd = {}
	for id = 50, 60 do table.insert(crowd, s:join(id, "T" .. id)) end
	Teams.mix(crowd)
	local function counts()
		local list = {}
		for _, id in { "Red", "Blue", "Green" } do
			local count = 0
			for _, player in crowd do if Teams.of(player) == id then count += 1 end end
			table.insert(list, count)
		end
		table.sort(list)
		return table.concat(list, " ")
	end
	check(`eleven players in three teams: {counts()}`, counts() == "3 4 4")
	local red = Teams.of(crowd[1])
	for index = #crowd, 2, -1 do if Teams.of(crowd[index]) == red then s:leave(crowd[index]) table.remove(crowd, index) end end
	Teams.clear() Teams.mix(crowd)
	for id = 61, 63 do local new = s:join(id, "New" .. id) Teams.add(new) table.insert(crowd, new) end
	check(`who comes later goes to the smaller one: {counts()}`, counts() == (if #crowd == 11 then "3 4 4" elseif #crowd == 12 then "4 4 4" else "4 4 5"))
	check("friends are in the same team", Teams.friends(crowd[1], crowd[1]) and (function() for _, other in crowd do if Teams.friends(crowd[1], other) ~= (Teams.of(crowd[1]) == Teams.of(other)) then return false end end return true end)())
	for _, player in crowd do s:leave(player) end

	-- a shop of the game
	local Wallet, Inventory, Shop = s.kit("Wallet"), s.kit("Inventory"), s.kit("Shop")
	Wallet.start({ coins = 1000 })
	Inventory.start({ apple = { name = "Apple", stack = 10 }, boots = { name = "Boots" }, crown = { name = "Crown" } }, { room = 3 })
	check("a shop that buys back for more does not open", not pcall(Shop.start, { apple = { price = { coins = 3 }, sell = { coins = 4 } } }) and not pcall(Shop.start, { apple = { price = { coins = 2.5 } } }))
	Shop.start({ apple = { price = { coins = 3 }, sell = { coins = 1 } }, boots = { price = { coins = 25 }, once = true }, crown = { price = { coins = 10 }, at = "smith" }, speed = { price = { coins = 5 }, most = 1, give = function(data, amount) if data.speed >= 2 then return false, "You are fast enough." end data.speed += amount end } })
	s.data.update(ann, function(data) data.coins = 100 data.items = {} end)
	check("buying takes the price and gives the thing", Shop.buy(ann, "apple", 5) and s.of(ann).coins == 85 and s.of(ann).items.apple == 5)
	local bad = 0
	for _, amount in { 0, -1, 1.5, 0 / 0, math.huge, 1000 } do if Shop.buy(ann, "apple", amount) then bad += 1 end end
	check("strange amounts buy nothing", bad == 0 and s.of(ann).coins == 85 and not Shop.buy(ann, "moon", 1))
	check("some things come once", Shop.buy(ann, "boots", 1) and select(2, Shop.buy(ann, "boots", 1)) == "You have this already." and s.of(ann).coins == 60)
	check("a reason for every no", select(2, Shop.buy(ann, "apple", 30)) == "You need 30 more coins." and select(2, Shop.buy(ann, "crown", 1)) == "Come closer to the shop." and select(2, Shop.buy(ann, "speed", 2)) == "That amount is not possible.")
	part(s, "Shop", ann.Character:GetPivot().Position + Vector3.new(10, 0, 0), nil, { Id = "smith" })
	check("near the smith it works", Shop.buy(ann, "crown", 1) and s.of(ann).coins == 50)
	check("a full bag costs nothing", select(2, Shop.buy(ann, "apple", 6)) == "Your bag is full." and s.of(ann).coins == 50 and s.of(ann).items.apple == 5)
	check("something else than a thing", Shop.buy(ann, "speed") and Shop.buy(ann, "speed") and select(2, Shop.buy(ann, "speed")) == "You are fast enough." and s.of(ann).coins == 40 and s.of(ann).speed == 2)
	local boots
	for id, thing in s.of(ann).items do if type(thing) == "table" and thing.kind == "boots" then boots = id end end
	check("selling gives the price of the list", Shop.sell(ann, "apple", 2) and s.of(ann).coins == 42 and s.of(ann).items.apple == 3 and not Shop.sell(ann, "apple", 99) and not Shop.sell(ann, "apple", -3) and not Shop.sell(ann, "apple", 0.5) and select(2, Shop.sell(ann, boots)) == "Nobody buys this." and s.of(ann).coins == 42)

	-- figures that walk
	local Walker, Bots = s.kit("Walker"), s.kit("Bots")
	Bots.start({ names = { "Ada", "Milo" } })
	local bot = Bots.add(CFrame.new(0, 3, 300))
	check("a bot says that it is one", string.sub(bot.name, 1, 4) == "Bot " and bot.model.Humanoid.DisplayName == bot.name and bot.model:GetAttribute("Bot") == true and Things.state[bot.model.HumanoidRootPart].owner == nil)
	local function at() return bot.model:GetPivot().Position end
	local arrived = s:go(function() return bot.walker:goAsync(Vector3.new(50, 3, 300)) end, 60)
	check("it walks there", arrived and (at() - Vector3.new(50, 3, 300)).Magnitude < 3 and (s.pathsAsked or 0) == 0)
	local wall = part(s, "Wall", Vector3.new(80, 5, 300), Vector3.new(2, 20, 40))
	s.ways = function(from, to) return { from, Vector3.new(70, 3, 330), Vector3.new(95, 3, 330), to } end
	arrived = s:go(function() return bot.walker:goAsync(Vector3.new(110, 3, 300)) end, 60)
	check("round a wall", arrived and (at() - Vector3.new(110, 3, 300)).Magnitude < 3 and s.pathsAsked == 1)
	s.ways = function(from, to) return { from, to } end -- the map is wrong: straight through the wall
	local from = world.clock.now
	arrived = s:go(function() return bot.walker:goAsync(Vector3.new(40, 3, 300)) end, 120)
	check(`a wrong way ends, it does not hang ({world.clock.now - from // 1} s)`, not arrived and world.clock.now - from < 60)
	s.ways = function() return nil end
	check("no way is no way", not s:go(function() return bot.walker:goAsync(Vector3.new(40, 3, 300)) end, 60))
	wall:Destroy()
	s.ways = nil
	ann.Character:PivotTo(CFrame.new(150, 3, 300))
	bot.walker:follow(function() return if ann.Character.Humanoid.Health > 0 then ann.Character:GetPivot().Position else nil end)
	for step = 1, 60 do ann.Character:PivotTo(CFrame.new(150 + step, 3, 300 + step)) world:run(0.1) end
	world:run(8)
	check(`it follows somebody who runs ({at() - ann.Character:GetPivot().Position})`, (at() - ann.Character:GetPivot().Position).Magnitude < 6)
	bot.walker:stop() world:run(0.3)
	local stood = at()
	ann.Character:PivotTo(CFrame.new(0, 3, 300)) world:run(2)
	check("and stops when told", (at() - stood).Magnitude < 1)
	bot.model:Destroy()

	-- bots in a round, the field of a map
	local storage = Things.new(s, "Folder")
	storage.Name, storage.Parent = "Maps", s:service("ServerStorage")
	local map = Things.new(s, "Model")
	map.Name, map.Parent = "yard", storage
	map:SetAttribute("Title", "The Yard")
	for index = 1, 9 do part(s, "Spawn", Vector3.new(2000 + index * 4, 0, 0), nil, nil, map) end
	local field = part(s, "Area", Vector3.new(2020, 0, 0), Vector3.new(200, 60, 200), nil, map)
	field.Name = "Field"
	part(s, "Spawn", Vector3.new(0, 0, 0))
	s.kit("Maps").start({ players = 8 })
	local Rounds, overs, walked = s.kit("Rounds"), {}, 0
	local current
	Rounds.start({ lobby = 2, prepare = 1, play = 20, result = 2, least = 1, last = true, fill = function(round) return Bots.fill(round, 4) end,
		begin = function(round) current = round Bots.play(round, function(one) while true do one.walker:goAsync(Vector3.new(2020 + math.random(-30, 30), 3, math.random(-30, 30))) walked += 1 s.task.wait(0.2) end end) end,
		over = function(_, why, winners) table.insert(overs, { why = why, winners = winners }) end })
	s:leave(bob)
	for _ = 1, 40 do if not current then world:run(0.5) end end
	world:run(4)
	local bots = 0
	local function isBot(member) return Things.kind(member) == "table" end -- an object of the lab is a table too
	for _, member in current.players do if isBot(member) then bots += 1 if (member.model:GetPivot().Position - Vector3.new(2020, 3, 0)).Magnitude > 60 then bots = -99 end end end
	check(`one player and three bots play ({bots})`, bots == 3 and #current.people == 1 and Rounds.isIn(ann) and walked > 0 and ann.Character:GetPivot().Position.X > 1900)
	current.players[2].model.Humanoid.Health = 0
	current.players[3].model:PivotTo(CFrame.new(2500, 3, 0))
	world:run(0.5)
	check("a bot that falls or leaves the field is out", not Rounds.isIn(current.players[2]) and not Rounds.isIn(current.players[3]) and Rounds.isIn(current.players[4]) and Rounds.phase() == "Playing")
	ann.Character:PivotTo(CFrame.new(2500, 3, 0)) world:run(0.4)
	check("so is a player, and the last bot wins", overs[1] and overs[1].why == "last" and overs[1].winners[1] == current.players[4] and string.find(s:service("ReplicatedStorage").State.Round:GetAttribute("Winners"), "Bot ", 1, true) ~= nil)
	world:run(2.5)
	check("the bots are gone afterwards", (function() for _, child in s:service("Workspace"):GetChildren() do if child:GetAttribute("Bot") then return false end end return true end)())
	check("no error on the way", s:loud("error") == "")
	s:die()
end, {
	{ "things stand inside each other", "PlotRules", "if spot.x < other.x + w and other.x < spot.x + wide", "if false and other.x < spot.x + wide" },
	{ "a turned thing keeps its old squares", "PlotRules", "if turn % 2 == 1 then", "if false then" },
	{ "a message writes more than a place", "Plots", "local clean = { id = spot.id, x = spot.x, z = spot.z, turn = spot.turn }", "local clean: any = table.clone(spot)" },
	{ "building from anywhere", "Plots", "elseif not place or Touch.distance(plot.floor, place) > (settings.near or 40) then", "elseif false then" },
	{ "a leaving player keeps his land", "Plots", "taken[plot.floor] = nil", "" },
	{ "an area is always straight", "Zones", "local at, half = part.CFrame:PointToObjectSpace(place), part.Size / 2", "local at, half = place - part.CFrame.Position, part.Size / 2" },
	{ "a coin comes from anywhere", "Touch", "or Touch.distance(part, place) > reach then", "then" },
	{ "a coin pays at every touch", "Touch", "mine[part] = os.clock()", "" },
	{ "checkpoints can be jumped over", "Checkpoints", "order <= now + 1 + skip", "true" },
	{ "late guests go to the first team", "Teams", "if count < least then", "if team == sides[1] then" },
	{ "a shop sells half things", "Shop", "elseif amount % 1 ~= 0 or amount < 1 or", "elseif" },
	{ "selling does not take the thing", "Shop", "if not Inventory.take(save, key, pieces) then", "if false then" },
	{ "a figure walks against a wall for ever", "Walker", "elseif os.clock() - began > time then", "elseif false then" },
	{ "bots stay after the round", "Bots", "round.trove:Add(bot.model)", "" },
	{ "nobody notices who leaves the field", "Rounds", "if at and not Maps.inside(at) then", "if false then" },
})

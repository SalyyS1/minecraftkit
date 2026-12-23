--!nonstrict
-- Saves: opened once, changed all or nothing, never lost, never doubled, whatever the store and the servers do.
local Lab = require("./lab")
local roblox = require("@lune/roblox")
local KIT = "@game/ServerScriptService/Kit/"

local TEMPLATE = { coins = 0, gems = 5, items = {}, pet = false, notes = "secret" }

Lab.suite("data", function(check)
	local world = Lab.world({ frame = 1 / 30 })
	local function start(options, settings)
		local server = world:server(options)
		local PlayerData = server.require(KIT .. "PlayerData")
		local given = { store = "Players", template = TEMPLATE, private = { "notes" } }
		for name, value in settings or {} do
			given[name] = value
		end
		PlayerData.start(given)
		return server, PlayerData
	end
	local function visit(server, PlayerData, id, name)
		local player = server:join(id, name)
		server:go(function() return PlayerData.readyAsync(player) end)
		return player
	end

	-- found, new, could not be read
	local a, DataA = start()
	local seen = {}
	DataA.onLoaded(function(player, data, isNew) seen[player.Name] = { coins = data.coins, isNew = isNew } end)
	local ann = visit(a, DataA, 1, "Ann")
	world:run(0.1)
	check("a new player gets the start values", seen.Ann and seen.Ann.isNew and DataA.get(ann).coins == 0 and DataA.get(ann).gems == 5)
	check("the save says that it is open", ann:GetAttribute("Save") == "open")
	check("the start values are a copy, not the template itself", DataA.get(ann).items ~= TEMPLATE.items)

	-- all or nothing
	local ok, answer = DataA.update(ann, function(data) data.coins += 30 data.items.boots = 1 return "done" end)
	check("a change works and gives its answer", ok and answer == "done" and DataA.get(ann).coins == 30 and DataA.get(ann).items.boots == 1)
	ok, answer = DataA.update(ann, function(data) data.coins -= 100 return false, "You need 70 more coins." end)
	DataA.update(ann, function(data) data.gems = 5 end)
	check("a refusal changes nothing and gives the reason", not ok and answer == "You need 70 more coins." and DataA.get(ann).coins == 30)
	ok, answer = DataA.update(ann, function(data) data.coins += 100 data.items.hat = 1 error("the pet is missing") end)
	check("a function that breaks halfway changes nothing", not ok and answer == DataA.BROKEN and DataA.get(ann).coins == 30 and not DataA.get(ann).items.hat)
	check("and the maker reads where it broke", string.find(a:loud("error"), "the pet is missing", 1, true) ~= nil)
	ok = DataA.update(ann, function(data) data.coins += 100 a.task.wait(0.1) data.coins += 100 end)
	world:run(1)
	check("a function that waits changes nothing, also not later", not ok and DataA.get(ann).coins == 30)
	ok = DataA.update(ann, function(data) data.coins = 1 DataA.update(ann, function(inner) inner.gems = 0 end) end)
	check("a change inside a change is refused", not ok and DataA.get(ann).coins == 30 and DataA.get(ann).gems == 5)
	ok = DataA.update(ann, function(data) data.coin = 5 end)
	check("a field with a typing mistake is refused", not ok and DataA.get(ann).coin == nil and string.find(a:loud("error"), 'no field "coin"', 1, true) ~= nil)
	ok = DataA.update(ann, function(data) data.coins = "many" end)
	check("a number cannot turn into a text", not ok and DataA.get(ann).coins == 30)
	ok = DataA.update(ann, function(data) data.items = nil end)
	check("a field cannot disappear", not ok and DataA.get(ann).items.boots == 1)
	ok = DataA.update(ann, function(data) data.pet = { kind = "cat" } end)
	check("false in the template stands for nothing yet", ok and DataA.get(ann).pet.kind == "cat")
	local circle = {}
	circle.me = circle
	local refused = 0
	local bad = { roblox.Vector3.new(1, 2, 3), 0 / 0, math.huge, "\255", { 1, nil, 3 }, { 1, name = 2 }, { [12345] = true }, { [{}] = 1 }, print, circle, a.game, { deep = { color = roblox.Color3.new() } } }
	for index = 1, 12 do
		if bad[index] ~= nil and not DataA.update(ann, function(data) data.items.thing = bad[index] end) and DataA.get(ann).items.thing == nil then
			refused += 1
		end
	end
	check(`what a store cannot keep is refused ({refused} of 12)`, refused == 12)
	check("the sentence names the place", string.find(a:loud("error"), "items.thing.deep.color is a Color3", 1, true) ~= nil)
	check("the picture cannot be written", not pcall(function() DataA.get(ann).coins = 5 end) and not pcall(function() DataA.get(ann).items.boots = 5 end))
	local before = DataA.get(ann).items
	DataA.update(ann, function(data) data.coins += 1 end)
	check("unchanged parts stay the same table", DataA.get(ann).items == before)
	local changes = {}
	DataA.onChanged("coins", function(_, new, old) table.insert(changes, `{old}>{new}`) end)
	DataA.update(ann, function(data) data.coins += 9 end)
	DataA.update(ann, function(data) data.gems += 1 end)
	world:run(0.1)
	check("listeners hear their field only", table.concat(changes, " ") == "31>40")

	-- the device
	local phone = a:device(ann)
	local MyData = phone.require("@game/ReplicatedStorage/Kit/Client/MyData")
	check("the device knows nothing at first", not MyData.ready())
	world:run(0.5)
	check("then it has the save", MyData.ready() and MyData.get("coins") == 40 and MyData.get("items").boots == 1)
	check("private fields and notes of the kit never travel", MyData.get("notes") == nil and MyData.get("_version") == nil)
	local shown = {}
	local stop = MyData.watch("coins", function(new, old) table.insert(shown, `{old}>{new}`) end)
	DataA.update(ann, function(data) data.coins = 50 data.notes = "more" end)
	world:run(0.3)
	check("watching starts with the value and follows it", table.concat(shown, " ") == "nil>40 40>50")
	stop()
	DataA.update(ann, function(data) data.coins = 51 end)
	world:run(0.3)
	check("and ends when wanted", #shown == 2 and MyData.get("coins") == 51)
	check("the device cannot write its copy", not pcall(function() MyData.get("items").boots = 99 end))
	local leaked = false
	for _, message in a.sent do
		if message.name == "kitSave" and (message.args[1].notes or message.args[1]._version) then leaked = true end
	end
	check("nothing private was ever sent", not leaked)

	-- leaving and coming back
	DataA.onLeaving(function(_, data) data.gems = 77 end)
	a:leave(ann)
	local b, DataB = start()
	local again = visit(b, DataB, 1, "Ann")
	check("the next server sees everything, also what was written on leaving", DataB.get(again).coins == 51 and DataB.get(again).gems == 77 and DataB.get(again).pet.kind == "cat")
	check("no change after leaving", DataA.update(ann, function(data) data.coins = 0 end) == false)

	-- two servers, one save
	DataB.update(again, function(data) data.coins = 60 end)
	local c, DataC = start()
	local twice = c:join(1, "Ann")
	world:run(12)
	check("a second server takes over what the first one knew", DataC.get(twice) and DataC.get(twice).coins == 60)
	check("the first one let go and sent the player away", DataB.get(again) == nil and string.find(Lab.state(again).kicked or "", "another server", 1, true) ~= nil)

	-- a server dies
	DataC.update(twice, function(data) data.coins = 70 end)
	c:go(function() return DataC.storedAsync(twice, function(saved) return saved.coins == 70 end) end)
	DataC.update(twice, function(data) data.coins = 9999 end)
	c:die()
	local d, DataD = start()
	local back = d:join(1, "Ann")
	world:run(9)
	check("the loading screen can say that the save is still held", back:GetAttribute("Save") == "waiting")
	world:run(45)
	check("after a crash the last stored state comes back within a minute", DataD.get(back) and DataD.get(back).coins == 70)

	-- stored means stored
	world.fault = function() return "fails" end
	DataD.update(back, function(data) data.coins = 80 end)
	local safe = d:go(function() return DataD.storedAsync(back, function(saved) return saved.coins == 80 end, 20) end)
	check("during an outage nothing counts as stored", safe == false)
	check("a failing store is not healthy", (function() world:run(30) d:go(function() DataD.storedAsync(back, function() return false end, 30) end) return DataD.healthy() == false end)())
	world.fault = nil
	safe = d:go(function() return DataD.storedAsync(back, function(saved) return saved.coins == 80 end, 20) end)
	check("afterwards it is stored", safe == true and world:saved(1).coins == 80)
	world.fault = function(request) return if request.count % 2 == 0 then "stored, says failed" else nil end
	DataD.update(back, function(data) data.coins += 1 end)
	safe = d:go(function() return DataD.storedAsync(back, function(saved) return saved.coins == 81 end, 30) end)
	world.fault = nil
	check("a write that worked but said it failed changes nothing twice", safe and world:saved(1).coins == 81)

	-- could not be read is not new
	d:close()
	check("a server that closes saves everybody in time", d.closed and world:saved(1).coins == 81 and world.cloud.Players.User_1.MetaData.ActiveSession == nil)
	world.fault = function() return "fails" end
	local e, DataE = start()
	local locked = e:join(1, "Ann")
	world:run(130)
	check("a save that cannot be read sends the player away with a friendly text", DataE.get(locked) == nil and string.find(Lab.state(locked).kicked or "", "Nothing is lost", 1, true) ~= nil)
	world.fault = nil
	world:run(30)
	check("and the old save is untouched", world:saved(1).coins == 81)
	world.fault = function(request) return if request.count < world.requests + 1 and world.clock.now < e.slow then "fails" else nil end
	e.slow = world.clock.now + 20
	local patient = visit(e, DataE, 1, "Ann")
	world.fault = nil
	check("a short outage is only a longer start", DataE.get(patient).coins == 81)
	e:leave(patient)
	world:run(3)

	-- versions
	local migrations = { function(data) data.gold = data.coins * 2 data.coins = 0 end, function(data) data.gold += 1 data.pet = false end }
	local f, DataF = start(nil, { migrations = migrations, template = { coins = 0, gems = 5, items = {}, pet = false, notes = "", gold = 0, hats = {} } })
	local new = visit(f, DataF, 1, "Ann")
	check("old saves are upgraded step by step", DataF.get(new).gold == 163 and DataF.get(new).coins == 0)
	check("fields added later get their start value", type(DataF.get(new).hats) == "table")
	f:leave(new)
	world:run(3)
	new = visit(f, DataF, 1, "Ann")
	check("no step runs twice", DataF.get(new).gold == 163)
	local fresh = visit(f, DataF, 5, "Eve")
	check("a new player skips the steps", DataF.get(fresh).gold == 0)
	f:leave(new)
	f:leave(fresh)
	world:run(3)
	local old, DataOld = start()
	local early = old:join(1, "Ann")
	world:run(3)
	check("an older server refuses a newer save", DataOld.get(early) == nil and string.find(Lab.state(early).kicked or "", "older version", 1, true) ~= nil and world:saved(1).gold == 163)
	local g, DataG = start(nil, { migrations = { migrations[1], migrations[2], function(data) data.gold = 0 error("typing mistake") end }, template = { coins = 0, gold = 0 } })
	early = g:join(1, "Ann")
	world:run(3)
	check("a step that breaks leaves the save as it was", DataG.get(early) == nil and world:saved(1).gold == 163 and world:saved(1)._version == 3)

	-- letters
	local h, DataH = start()
	local i, DataI = start()
	local full = true
	for _, Data in { DataH, DataI } do
		Data.onPost("gift", function(data, letter)
			if full then return false end
			data.coins += letter.coins
		end)
	end
	local ben, cat = visit(h, DataH, 20, "Ben"), visit(i, DataI, 30, "Cat")
	check("a letter to a player of another server is written", h:go(function() return DataH.postAsync(30, "gift", { coins = 5 }) end) == true)
	check("a letter to somebody who is not here is written", h:go(function() return DataH.postAsync(40, "gift", { coins = 7 }) end) == true)
	world:run(5)
	check("a handler that says false keeps the letter", DataI.get(cat).coins == 0)
	full = false
	i:leave(cat)
	world:run(3)
	cat = visit(i, DataI, 30, "Cat")
	world:run(2)
	check("then it comes at the next visit", DataI.get(cat).coins == 5)
	i:die() -- before anything was saved
	local j, DataJ = start()
	DataJ.onPost("gift", function(data, letter) data.coins += letter.coins end)
	cat = visit(j, DataJ, 30, "Cat")
	world:run(2)
	check("goods and `letter read` are one step: after a crash neither is lost or doubled", DataJ.get(cat).coins == 5)
	j:leave(cat)
	world:run(3)
	cat = visit(j, DataJ, 30, "Cat")
	world:run(2)
	check("and it is given once", DataJ.get(cat).coins == 5)
	local dan = visit(j, DataJ, 40, "Dan")
	world:run(1)
	check("a newcomer finds his letter", DataJ.get(dan).coins == 7)

	-- the calm of ordinary play
	for _, server in { a, b, d, e, f, g, i } do server:die() end
	local writes = world.writes
	world:run(660)
	check(`eleven minutes of two players cost few writes ({world.writes - writes})`, world.writes - writes <= 12)

	-- Studio
	local studio, DataS = start({ studio = true })
	local tester = visit(studio, DataS, 40, "Dan")
	DataS.update(tester, function(data) data.coins = 123456 end)
	studio:go(function() DataS.storedAsync(tester, function(saved) return saved.coins == 123456 end, 5) end)
	check("Studio plays with a copy in memory", DataS.get(tester).coins == 123456)
	studio:leave(tester)
	world:run(5)
	check("and never writes into real saves", world:saved(40).coins == 7)

	-- small things
	local gone = h:join(50, "Gus")
	h:leave(gone)
	check("someone who leaves at once blocks nothing", h:go(function() return DataH.readyAsync(gone) end) == false)
	world.twice = true
	local zoe = visit(h, DataH, 60, "Zoe")
	DataH.update(zoe, function(data) data.coins += 1 end)
	h:leave(zoe)
	world:run(3)
	world.twice = false
	check("a store that calls its function twice changes nothing twice", world:saved(60).coins == 1)
	local lacks, why = pcall(DataH.need, "codes", {}, "Codes")
	check("a module says which field it needs", not lacks and string.find(tostring(why), "Codes needs the field codes = {} in Data/Template.luau", 1, true) ~= nil)
	check("a template may not use names of the kit", not pcall(start, nil, { template = { _receipts = {} } }))
	check("a template must be storable", not pcall(start, nil, { template = { home = roblox.Vector3.new() } }))
	ben = ben and DataH.get(ben)
	check("Ben still has his save after all this", ben and ben.coins == 0)
end, {
	{ "a failed load plays with empty data", "PlayerData", "if not profile then", "if not profile then\n\t\tprofile = store.Mock:StartSessionAsync(key(player.UserId))\n\tend\n\tif not profile then" },
	{ "an older server writes over a newer save", "PlayerData", "if version > newest then", "if false then" },
	{ "the steps run at every visit", "PlayerData", "profile.Data._version = newest", "" },
	{ "a broken step is saved half", "PlayerData", "profile.Data = Values.copy(profile.LastSavedData)", "" },
	{ "Studio writes into real saves", "PlayerData", "if RunService:IsStudio() and not given.realSavesInStudio then", "if false then" },
	{ "nobody checks what a store can keep", "Draft", " or Values.unstorable(value, field)", "" },
	{ "a function may wait", "Draft", 'elseif coroutine.status(thread) ~= "dead" then', "elseif false then" },
	{ "half a change stays after an error", "Draft", "if problem then\n\t\t\trestore()", "if problem then" },
	{ "half a change stays after a refusal", "Draft", "elseif answer == false then\n\t\t\trestore()", "elseif answer == false then" },
	{ "typing mistakes make new fields", "Draft", "elseif start == nil then", "elseif false then" },
	{ "private fields travel", "PlayerData", " and not table.find(settings.private or {}, field)", "" },
	{ "leaving does not free the save", "PlayerData", "saves[player].profile:EndSession()", "" },
	{ "stored is believed from memory", "PlayerData", "while not test(profile.LastSavedData)", "while not test(profile.Data)" },
	{ "new fields stay empty", "PlayerData", "profile:Reconcile()", "" },
	{ "letters are given again and again", "PlayerData", "processed()", "" },
	{ "a refused letter is thrown away", "PlayerData", "if ok then\n\t\t\tprocessed()", "if true then\n\t\t\tprocessed()" },
	{ "a save that cannot be read is waited for without an end", "PlayerData", " or os.clock() - begun > PATIENCE", "" },
	{ "the picture is the save itself", "Values", "return table.freeze(new)", "return new" },
})

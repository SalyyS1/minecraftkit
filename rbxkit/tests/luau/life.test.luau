--!nonstrict
-- Reasons to come back and tools of the owner: codes, presents, tasks, badges, options, steps, rankings, commands, configs.
local Lab = require("./lab")
local KIT = "@game/ServerScriptService/Kit/"
local TEMPLATE = { coins = 0, gems = 0, codes = {}, daily = { at = 0, day = 0, row = 0 }, quests = {}, counts = {}, achieved = {}, settings = {}, steps = {}, wins = 0 }

local function start(world, how)
	local s = world:server(how)
	local function kit(name) return s.require(KIT .. name) end
	s.data = kit("PlayerData")
	s.kit = kit
	s.data.start({ store = "Players", template = TEMPLATE })
	function s.visit(id, name, settings)
		local player = s:join(id, name, settings)
		s:go(function() s.data.readyAsync(player) end)
		return player
	end
	function s.of(player) return s.data.get(player) end
	return s
end

Lab.suite("life", function(check)
	local world = Lab.world({ frame = 1 / 15 })
	local s = start(world)
	local ann = s.visit(1, "Ann")

	-- codes
	local Codes = s.kit("Codes")
	Codes.start({ WELCOME = { coins = 100 }, OLD = { coins = 5, ends = "2020-01-01" }, FULL = { coins = -1 } }, function(data, gift)
		if gift.coins < 0 then data.coins += 77 return false end
		data.coins += gift.coins
	end)
	local ok, say = Codes.redeem(ann, " welc ome ")
	check("a code works, whatever the letters look like", ok and s.of(ann).coins == 100)
	ok, say = Codes.redeem(ann, "WELCOME")
	check("but only once", not ok and say == "You have used this code already." and s.of(ann).coins == 100)
	check("wrong and old codes are told apart", select(2, Codes.redeem(ann, "HELLO")) == "This code does not exist." and select(2, Codes.redeem(ann, "OLD")) == "This code has ended.")
	ok, say = Codes.redeem(ann, "FULL")
	check("without room the code is not used up and nothing is given", not ok and s.of(ann).codes.FULL == nil and s.of(ann).coins == 100)
	Codes.also({ Live1 = { coins = 7 } })
	check("a code can be added later", Codes.redeem(ann, "live1") and s.of(ann).coins == 107)
	check("a wrong date stops the start", not pcall(Codes.start, { X = { ends = "tomorrow" } }, function() end))

	-- the calendar
	local Daily = s.kit("Daily")
	Daily.start({ { coins = 10 }, { coins = 20 }, { coins = 30 } }, function(data, gift) data.coins += gift.coins end)
	local HOUR, now = 3600, world.epoch
	local data = { daily = { at = 0, day = 0, row = 0 }, coins = 0 }
	local function claim(at) return (Daily.use(data, at)) end
	check("the first present is there at once", claim(now) and data.coins == 10 and not claim(now + 5))
	check("after 19 hours it is too early, after 20 it is ready", not claim(now + 19 * HOUR) and claim(now + 20 * HOUR) and data.coins == 30 and data.daily.row == 2)
	check("one missed day keeps the row", claim(now + 20 * HOUR + 47 * HOUR) and data.daily.row == 3 and data.coins == 60)
	check("after a week the row begins again, the calendar goes on", claim(now + 300 * HOUR) and data.daily.row == 1 and data.daily.day == 4 and data.coins == 70)
	check("the state says how long to wait", Daily.state(data, now + 301 * HOUR).left == 19 * HOUR and Daily.state(data, now + 301 * HOUR).day == 5)
	check("a player gets his present", Daily.claim(ann) == true and s.of(ann).daily.day == 1 and Daily.claim(ann) == false)

	-- tasks
	local Quests = s.kit("Quests")
	local LIST = { first = { text = "Pick up 3 coins", count = "coin", need = 3, gift = { coins = 25 } } }
	for index = 1, 6 do LIST["day" .. index] = { text = "Do it", count = "race", need = 2, gift = { gems = 1 }, every = "day" } end
	for index = 1, 3 do LIST["week" .. index] = { text = "Do it", count = "boss", need = 1, gift = { gems = 5 }, every = "week" } end
	Quests.start(LIST, { today = 3, week = 2, give = function(save, gift) save.coins += gift.coins or 0 save.gems += gift.gems or 0 end })
	Quests.note(ann, "coin", 2)
	local coins = s.of(ann).coins
	check("not finished, no reward", Quests.claim(ann, "first") == false and s.of(ann).coins == coins)
	Quests.note(ann, "coin", 5)
	check("finished: the reward comes once", Quests.claim(ann, "first") == true and Quests.claim(ann, "first") == false and s.of(ann).coins == coins + 25 and s.of(ann).quests.first.have == 3)
	check("nobody claims a task that does not exist", Quests.claim(ann, "nothing") == false)
	Quests.note(ann, "race", 2)
	local open, done = Quests.list(ann), 0
	for _, quest in open do if quest.done and quest.count ~= "coin" and string.sub(quest.id, 1, 3) == "day" then done += 1 end end
	check("three of the daily tasks are open today, two of the week", #open == 6 and done == 3)
	local t = start(world)
	local bob = t.visit(2, "Bob")
	t.kit("Quests").start(LIST, { today = 3, week = 2, give = function() end })
	local mine, his = {}, {}
	for _, quest in Quests.list(ann) do table.insert(mine, quest.id) end
	for _, quest in t.kit("Quests").list(bob) do table.insert(his, quest.id) end
	check("every server has the same tasks today", table.concat(mine, " ") == table.concat(his, " "))
	local changes = 0
	for day = 1, 30 do
		local list = {}
		for id in Quests.open(now + day * 86400) do if string.sub(id, 1, 3) == "day" then table.insert(list, id) end end
		table.sort(list)
		if table.concat(list, " ") ~= table.concat(mine, " ", 1, 3) then changes += 1 end
		if #list ~= 3 then changes = -100 end
	end
	check("the next days bring others", changes > 20)
	local save = { quests = {}, coins = 0, gems = 0 }
	local today = nil
	for id in Quests.open(now) do if string.sub(id, 1, 3) == "day" then today = id end end
	Quests.count(save, "race", 1, now)
	local again = now + 86400
	while not Quests.open(again)[today] do again += 86400 end
	Quests.count(save, "race", 1, again)
	check("half a task of another day is worth nothing", save.quests[today].have == 1 and Quests.use(save, today) == false)

	-- badges
	local Achievements = s.kit("Achievements")
	local reached = {}
	Achievements.start({
		win1 = { text = "Win", count = "wins", need = 1, badge = 11, gift = { gems = 2 } }, win3 = { text = "Win 3", count = "wins", need = 3, badge = 0 },
		high = { text = "Climb 100", count = "height", need = 100, badge = 12 },
	}, { give = function(saved, gift) saved.gems += gift.gems end, reached = function(_, id) table.insert(reached, id) end })
	local gems = s.of(ann).gems
	Achievements.note(ann, "wins") Achievements.note(ann, "wins")
	world:run(1)
	check("the first win is a badge and a gift, once", table.concat(reached, " ") == "win1" and s.of(ann).gems == gems + 2 and #world.badges == 1 and s.of(ann).achieved.win1 == 2)
	world.badgesDown = true
	Achievements.best(ann, "height", 90) Achievements.best(ann, "height", 40) Achievements.best(ann, "height", 120) Achievements.best(ann, "height", 130)
	world:run(1)
	check("the best value counts; a badge that failed is remembered", s.of(ann).counts.height == 130 and s.of(ann).achieved.high == 1 and #world.badges == 1)
	world.badgesDown = nil
	s:leave(ann)
	world:run(3)
	ann = s.visit(1, "Ann")
	world:run(1)
	check("and given at the next visit", #world.badges == 2 and s.of(ann).achieved.high == 2)

	-- options
	local Net, Settings = s.require("@game/ReplicatedStorage/Kit/Net"), s.kit("Settings")
	Settings.start({ music = { start = 0.5, check = Net.number(0, 1) }, shake = { start = true, check = Net.flag() } })
	world:run(0.2)
	local before = s.of(ann).coins
	check("a player changes his options", Settings.set(ann, "music", 0.2) and Settings.get(ann, "music") == 0.2 and Settings.get(ann, "shake") == true)
	check("and nothing else", not Settings.set(ann, "coins", 1e9) and not Settings.set(ann, "music", 7) and not Settings.set(ann, "shake", "yes") and not Settings.set(ann, "_receipts", {}) and s.of(ann).coins == before and Settings.get(ann, "music") == 0.2)

	-- the first steps
	local Steps = s.kit("Steps")
	Steps.start({ "joined", "first coin", "first buy" })
	local cem = s.visit(3, "Cem")
	world:run(10)
	Steps.done(cem, "first coin") Steps.done(cem, "first coin")
	local report = Steps.report(cem)
	check("steps are counted once and with their second", #report == 2 and report[1].name == "joined" and report[2].at > 9 and report[2].at < 12)
	local logged = {}
	for _, line in world.statistics do if line.name == "onboarding" and line.player == "Cem" then table.insert(logged, `{line.values[1]} {line.values[2]}`) end end
	check("the official funnel gets number and name", table.concat(logged, ", ") == "1 joined, 2 first coin")
	s:leave(cem) world:run(3)
	cem = s.visit(3, "Cem")
	Steps.done(cem, "first coin")
	local count = 0
	for _, line in world.statistics do if line.name == "onboarding" and line.player == "Cem" then count += 1 end end
	check("a second visit repeats nothing", count == 2)
	check("a wrong name is told", not pcall(Steps.done, cem, "first cion"))

	-- rankings
	local Leaderboard = s.kit("Leaderboard")
	local Wins = Leaderboard.new("Wins", { top = 3 })
	local Big = Leaderboard.new("Gold", { top = 3, big = true })
	Leaderboard.stats({ { "Coins", function(saved) return saved.coins end }, { "Wins", function(saved) return saved.wins end } })
	s.data.update(ann, function(saved) saved.coins = 321 end)
	world:run(0.2)
	check("the list of Roblox follows the save", ann.leaderstats.Coins.Value == 321 and ann.leaderstats:GetChildren()[1].Name == "Coins")
	local writes = world.writes
	for index = 1, 40 do Wins:put(ann, index) end
	Wins:put(cem, 12) Big:put(ann, 1.5e40)
	world:run(70)
	check(`forty changes are one write ({world.writes - writes})`, world.writes - writes <= 5 and world.cloud.Wins["1"] == 40)
	world.names[99] = "Zed" world.cloud.Wins["99"] = 30 world.cloud.Wins["98"] = 1
	world:run(130)
	local list = Wins:list()
	check("the list has ranks and names, also of players who are not here", #list == 3 and list[1].name == "Ann" and list[2].name == "Zed" and list[2].value == 30 and list[3].rank == 3)
	check("giant numbers survive", math.abs(Big:list()[1].value / 1.5e40 - 1) < 1e-6)
	check("devices read it from an attribute", string.find(s:service("ReplicatedStorage").State.Leaderboards.Wins:GetAttribute("List"), '"name":"Zed"', 1, true) ~= nil)
	check("broken values are refused", not pcall(function() Wins:put(ann, 0 / 0) end) and not pcall(function() Wins:put(ann, -5) end))
	world.fault = function(request) return if request.store == "Wins" then "fails" else nil end
	Wins:put(ann, 41)
	world:run(130)
	check("without the store the old list stays", #Wins:list() == 3)
	world.fault = nil
	Wins:put(ann, 42)
	s:leave(ann)
	world:run(2)
	check("who leaves is written at once", world.cloud.Wins["1"] == 42)
	check("the owner can remove an entry", s:go(function() return Wins:removeAsync(99) end) and world.cloud.Wins["99"] == nil)

	-- commands
	local Commands = s.kit("Commands")
	Commands.start({ owners = { 5 }, ranks = { [77] = 200 } })
	local owner, chief, member, maker = s.visit(5, "Olga"), s.visit(6, "Chief", { ranks = { [77] = 220 } }), s.visit(7, "Mem", { ranks = { [77] = 100 } }), s.visit(1000, "Maker")
	world:run(1)
	s:type(member, "/set Mem coins 999999") s:type(cem, "/kick Olga")
	world:run(0.5)
	check("others can write what they want", s.of(member).coins == 0 and owner.Parent ~= nil)
	s:type(owner, "/set Mem coins 5") world:run(0.2)
	check("the owner can", s.of(member).coins == 5 and s:got(owner, "kitAnswer")[1][1] == "Mem: coins = 5" and #s:got(member, "kitAnswer") == 0)
	s:type(chief, "/set me coins 6") world:run(0.2)
	check("a high rank can, and the beginning of a name is enough", s.of(member).coins == 6)
	s:type(maker, "/set Mem coin 7") world:run(0.2)
	check("the maker of the game can; a wrong field is refused", string.find(s:got(maker, "kitAnswer")[1][1], 'no number "coin"', 1, true) ~= nil)
	Commands.add("boom", "boom", function() error("typing mistake") end)
	s:type(owner, "/boom") world:run(0.2)
	check("an error in a command is told and nothing more", string.find(s:got(owner, "kitAnswer")[2][1], "did not work", 1, true) ~= nil)
	s:type(owner, "/log") world:run(0.2)
	check("the log shows the newest lines", string.find(s:got(owner, "kitAnswer")[3][1], "1x [Commands] /boom", 1, true) ~= nil)

	-- live values
	world.config = { doubleCoins = true, dailyCoins = "many" }
	local Live = s.kit("Live")
	local heard = {}
	Live.onChanged("doubleCoins", function(new) table.insert(heard, tostring(new)) end)
	Live.start({ doubleCoins = false, dailyCoins = 50 })
	check("before the answer the game has its own values", Live.get("doubleCoins") == false and Live.get("dailyCoins") == 50)
	world:run(1)
	check("then those of Creator Hub, except a value of the wrong kind", Live.get("doubleCoins") == true and Live.get("dailyCoins") == 50 and heard[1] == "true")
	world.config = { doubleCoins = false }
	s.config.UpdateAvailable:Fire()
	world:run(0.5)
	check("a change arrives while the game runs", Live.get("doubleCoins") == false and heard[2] == "false")

	-- words of players
	local TextFilter = s.kit("TextFilter")
	local first, second
	s.task.spawn(function() first = TextFilter.shareAsync(cem, "my bad dog") end)
	s.task.spawn(function() second = table.pack(TextFilter.shareAsync(cem, "another text")) end)
	world:run(1)
	check("words are filtered, and only one text a minute goes through", first == "my ### dog" and second[1] == nil and string.find(second[2], "Please wait", 1, true) ~= nil)
	world:run(61)
	world.filterDown = true
	local shown, why = s:go(function() return TextFilter.shareAsync(cem, "hello") end)
	check("without the filter nothing is shown", shown == nil and why ~= nil)
	s:die() t:die()
end, {
	{ "a code works again and again", "Codes", "elseif data.codes[name] then", "elseif false then" },
	{ "a code never ends", "Codes", "elseif gift.ends and now >= Season.time(gift.ends) then", "elseif false then" },
	{ "a missed week throws back to day one", "DailyRules", "day = mine.day + 1,", "day = if now - mine.at <= KEEP then mine.day + 1 else 1," },
	{ "a present can be taken all day", "Daily", "if not state.ready then", "if false then" },
	{ "a reward is paid at every click", "Quests", "mine.taken = true", "" },
	{ "half a task of last week counts", "Quests", "if not mine or mine.turn ~= turn then", "if not mine then" },
	{ "the tasks differ from server to server", "QuestRules", "rules.week or 2, turn) do", "rules.week or 2, math.random(1, 1000000)) do" },
	{ "options are not checked", "Settings", "if not option or not option.check.test(value) then", "if not option then" },
	{ "everybody is the owner", "Commands", "if not player or not allowed[player.UserId] then", "if not player then" },
	{ "a low rank is enough", "Commands", "if rankAsync(player, group) >= rank then", "if rankAsync(player, group) > 0 then" },
	{ "the ranking is written at every change", "Leaderboard", "waiting[player.UserId] = math.floor(if given.big then value else math.min(value, 2 ^ 53))", "waiting[player.UserId] = value task.spawn(writeAsync, player.UserId)" },
	{ "a failed ranking empties the list", "Leaderboard", "if not ok then\n\t\t\t\treturn Log.warn(\"Leaderboard\", `{title} could not be read: {page}`) -- the old list stays\n\t\t\tend", "if not ok then page = {} end" },
	{ "unfiltered words are shown", "TextFilter", "return shown\nend\n\nfunction TextFilter.shareAsync", "return text\nend\n\nfunction TextFilter.shareAsync" },
	{ "two texts slip through at once", "TextFilter", "last[player] = os.clock() -- before the waiting, or two texts slip through at once", "" },
	{ "a step counts at every visit", "Steps", "if not data or data.steps[name] then", "if not data then" },
	{ "a wrong config stops the game", "Live", "if ok and value ~= nil and type(value) ~= type(default) then", "if false then" },
})

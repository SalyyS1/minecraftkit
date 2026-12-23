--!nonstrict
-- The windows on their other days: the save is late, nothing is there, the server says no or nothing at all, a clock runs out.
local Ui = require("./ui-lib")

local ROD = { id = "rod", name = "Willow Rod", price = 60, icon = "rod" }

Ui.suite("states", function(check, open, part)
	local function start()
		local one = open({ size = { 844, 390 }, calm = true, data = { coins = 100 } })
		one.Windows = one.kit("Interface/Windows")
		one.task = one.stage.globals.task
		function one.show(name: string)
			one.Windows.asked()
			one.go(one.UI.open, name)
			one.stage.wait(0.1)
		end
		function one.time(): number
			return one.stage.globals.workspace:GetServerTimeNow()
		end
		return one
	end

	part("wish", function()
		local one = start()
		local calls, answer = 0, nil
		one.go(function()
			one.kit("Screens/Shop").start({ title = "Stall", money = { key = "coins", icon = "coin" }, goods = { ROD }, buy = function()
				calls += 1
				while answer == nil do
					one.task.wait(0.1)
				end
				return answer[1], answer[2]
			end })
		end)
		one.show("Shop")
		one.press("Buy")
		one.stage.wait(0.5)
		check("while the server thinks the button says so", one.reads("One moment") and calls == 1)
		one.press("Buy")
		one.stage.wait(0.3)
		check("a second press asks nobody twice", calls == 1)
		answer = { false, "Your basket is full" }
		one.stage.wait(0.5)
		check("a no comes with its reason, and the price is back", one.reads("Your basket is full") and one.reads("60"))
		answer = nil
		one.press("Buy")
		one.stage.wait(8.6)
		check("a silent server is named and the button works again", one.reads("The server has not answered. Look at what you have before you try again.") and one.reads("60") and calls == 2)
	end)

	part("twice", function()
		local one = start()
		local count = 0
		for _ = 1, 2 do
			one.go(one.kit("Interface/States").wish, "the same", function()
				count += 1
				one.task.wait(1)
			end)
		end
		check("one wish at a time, whoever calls", count == 1)
	end)

	part("asked", function()
		local one = start()
		local seen = {}
		local States = one.kit("Interface/States")
		for i, answer in { { true, false, "Too far away" }, { true, true, "Thank you" }, { false }, { true } } do
			one.go(States.wish, `wish{i}`, function() return table.unpack(answer) end, nil, function(ok, why) seen[i] = { ok, why } end)
		end
		one.stage.wait(0.1)
		check("an answer of askAsync is read right", seen[1][1] == false and seen[1][2] == "Too far away" and seen[2][1] == true and seen[3][1] == false and seen[4][1] == true)
	end)

	part("error", function()
		local one = start()
		one.go(function()
			one.kit("Screens/Quests").start({ quests = function()
				return { { id = "a", text = "Catch one", icon = "fish", now = 1, of = 1, reward = { icon = "coin", amount = 5 } } }
			end, claim = function()
				error("no such quest")
			end })
		end)
		one.show("Quests")
		one.press("Claim")
		one.stage.wait(0.5)
		check("a broken call is told to the player and to the output", one.reads("That did not work. Please try again.") and one.warned("no such quest"))
	end)

	part("save", function()
		local one = start()
		local here, shown = false, false
		one.Core.lend("MyData", { ready = function() return here end, get = function() return nil end, watch = function() return function() end end })
		one.go(function()
			one.kit("Screens/Bag").start({ title = "Basket", key = "fish", items = function() return {} end,
				empty = { icon = "fish", text = "No fish yet", note = "The perch bite at the dock.", button = { text = "Show me", press = function() shown = true end } } })
		end)
		one.show("Bag")
		check("without the save the window waits and does not say empty", one.reads("One moment, your things are coming") and not one.reads("No fish yet"))
		one.stage.wait(22)
		check("a late save is explained", one.reads("Your things are not here yet"))
		here = true
		one.stage.wait(1)
		check("then the content comes by itself", one.reads("No fish yet"))
		one.press("Go")
		one.stage.wait(0.1)
		check("the empty bag shows the way to the first fish", shown)
	end)

	part("full", function()
		local one = start()
		one.go(function()
			one.kit("Screens/Bag").start({ title = "Basket", items = function()
				return { { id = "a", name = "Perch", icon = "fish" }, { id = "b", name = "Pike", icon = "fish" } }
			end, room = 2, full = "Marta buys them." })
		end)
		one.show("Bag")
		check("a full bag says it and what to do", one.reads("Full: 2 of 2") and one.reads("Marta buys them."))
		one.go(one.kit("Screens/Bag").choose, "b")
		one.stage.wait(0.2)
		local pike = one.find("b")
		check("the chosen thing is marked", pike ~= nil and pike:GetAttribute("Chosen") == true and one.find("a"):GetAttribute("Chosen") == nil)
	end)

	part("board", function()
		local one = start()
		local broken = true
		one.go(function()
			one.kit("Screens/Board").start({ boards = { { name = "coins", text = "Richest", icon = "coin" } }, rows = function()
				if broken then
					error("store is busy", 0)
				end
				return { { name = "Mia", value = 900 }, { name = "Kai", value = 610 } }
			end, me = function() return { place = 3, value = 604 } end })
		end)
		one.show("Board")
		one.stage.wait(0.6)
		check("a list that does not come is no empty list", one.reads("The list did not come") and one.warned("store is busy"))
		broken = false
		one.press("Go")
		one.stage.wait(0.6)
		check("trying again helps", one.reads("Kai") and not one.reads("The list did not come"))
		check("the own row says what is missing", one.reads("7 more to pass Kai"))
	end)

	part("vote", function()
		local one = start()
		local Vote = one.kit("Screens/Vote")
		local function vote(maps)
			one.go(function()
				Vote.show({ ends = one.time() + 3, vote = function() end, maps = maps })
			end)
			one.stage.wait(0.5)
		end
		vote({ { id = "a", name = "One" }, { id = "b", name = "Two" } })
		check("the vote is open", one.UI.current() == "Vote")
		one.stage.wait(6)
		check("nobody stays locked in a vote that is over", one.UI.current() == nil)
		vote({ { id = "a", name = "One" } })
		check("one map is no question", one.UI.current() == nil)
	end)

	part("bare", function()
		local one = start()
		local sizes = {}
		one.go(function()
			one.UI.window({ name = "Stand", title = "Stand", bare = true, body = function(body)
				table.insert(sizes, one.UI.device().units.X)
				one.kit("Interface/Drawn").words(body, "Balloons", 0, 0, 200, 40, 30)
			end })
		end)
		one.show("Stand")
		check("a bare window has no frame, no title bar and no cross", one.reads("Balloons") and one.find("TitleBar") == nil and one.find("Close") == nil)
		one.stage.resize(1280, 720)
		one.stage.wait(0.2)
		check("it is drawn anew for another size", #sizes >= 2 and sizes[1] ~= sizes[#sizes] and one.reads("Balloons"))
		one.go(one.UI.back)
		check("back closes it", one.UI.current() == nil)
	end)

	part("sizes", function()
		local one = open({ size = { 844, 390 }, calm = true, bare = true })
		local style = table.clone(Ui.style("sunny"))
		style.sizes = { quests = { row = 70, rwo = 1 } }
		one.go(function() one.UI.start(style) end)
		local Sizes = one.kit("Interface/Sizes")
		local quests
		one.go(function() quests = Sizes.of("quests") end)
		check("a style changes one number and keeps the others", quests.row == 70 and quests.sign == 34)
		check("a number that does not exist is named", one.warned("sizes.quests.rwo"))
	end)
end, {
	{ "a wish is sent twice", "States", "	if waiting[key] then\n		return\n	end", "", "twice" },
	{ "a silent server blocks the button for ever", "States", "task.delay(PATIENCE,", "task.delay(9999,", "wish" },
	{ "the reason of a no is lost", "States", "if type(why) == \"string\" then why else nil", "nil", "wish" },
	{ "a save on its way looks like an empty bag", "Choice", "or (plan.saved ~= false and not States.saved(cover, control.draw)) then", "then", "save" },
	{ "a broken list looks empty", "Board", "if not ok or type(rows) ~= \"table\" then", "if false then", "board" },
	{ "a vote never ends", "Vote", "		if shown == plan then", "		if false then", "vote" },
})

--!nonstrict
-- The ready screens as a player uses them: shop, bag, quests, gift, codes, trade, offers, vote, talk, first steps, loading.
local Ui = require("./ui-lib")

local GOODS = {
	{ id = "rod", name = "Willow Rod", price = 60, icon = "rod" }, { id = "boat", name = "Boat", price = 2400, icon = "boat" },
	{ id = "map", name = "Map", price = 10, icon = "map", locked = "Level 8" }, { id = "bag", name = "Basket", price = 5, icon = "bag" },
}

Ui.suite("screens", function(check, open, part)
	local one = open({ size = { 844, 390 }, calm = true, data = { coins = 100 } })
	local UI, stage = one.UI, one.stage
	local Windows = one.kit("Interface/Windows")
	local function show(name: string)
		Windows.asked()
		one.go(UI.open, name)
		stage.wait(0.1)
	end
	local sold = nil
	local fish = {}
	for i = 1, 30 do
		fish[i] = { id = `f{i}`, name = if i == 7 then "Old Pike" else `Perch {i}`, icon = "fish", rarity = "common" }
	end
	-- presses a button that stands in the card with this name
	local function pressIn(card: string, button: string)
		local place = one.find(card)
		for _, inner in if place then place:GetDescendants() else {} do
			if inner.Name == button and inner:IsA("GuiButton") then
				return stage.press(inner)
			end
		end
		return false, `no {button} in {card}`
	end

	part("shop", function()
		local bought = {}
		one.kit("Screens/Shop").start({
			title = "Stall", money = { key = "coins", icon = "coin" }, goods = GOODS, owned = function(id) return id == "bag" end, buy = function(id) table.insert(bought, id) end,
		})
		show("Shop")
		-- a tap on a card chooses it, the one button at the side buys it
		local function buy(id: string)
			stage.press(one.find(id))
			stage.wait(0.25)
			return one.press("Buy")
		end
		check("the first thing the player can pay for is chosen already", one.reads("Willow Rod") and one.press("Buy") and bought[1] == "rod")
		check("a tap on a card alone buys nothing", stage.press(one.find("boat")) and #bought == 1)
		stage.wait(0.25)
		check("the button says how much is missing before anybody presses it", one.reads("2,300 more coins"))
		stage.press(one.find("boat"))
		stage.wait(0.25)
		check("a second tap on the chosen card says why not yet", #bought == 1 and one.reads("2,300 more to go"))
		buy("boat")
		check("what is too dear is not bought", #bought == 1 and one.reads("2,300 more to go"))
		buy("map")
		check("a locked thing says how to get it", #bought == 1 and one.reads("Level 8") and one.reads("Comes with Level 8."))
		buy("bag")
		check("what is owned cannot be bought again", one.reads("Yours") and #bought == 1)
		one.change("coins", 5000)
		stage.wait(0.1)
		check("with more money the boat can be bought at once", buy("boat") and bought[2] == "boat")
		one.go(UI.close)
	end)

	part("bag", function()
		one.kit("Screens/Bag").start({ title = "Bag", items = function() return fish end, actions = { { text = "Sell", press = function(item) sold = item.id end } } })
		show("Bag")
		stage.press(one.find("f3"))
		check("the chosen thing stands at the side and its action knows it", one.press("Sell") and sold == "f3")
		one.find("Search").Input.Text = "pike"
		stage.wait(0.1)
		check("the search finds by name", one.find("f7") ~= nil and one.find("f3") == nil)
		one.go(UI.close)
	end)

	part("quests", function()
		local claimed = nil
		one.go(function()
			UI.hud({ buttons = { { name = "Quests", icon = "quest" }, { name = "Gift", icon = "gift" } } })
		end)
		local list = {
			{ id = "a", text = "Sail", icon = "boat", now = 1, of = 9 },
			{ id = "b", text = "Fish", icon = "fish", now = 3, of = 3, reward = { icon = "coin", amount = 50 } },
			{ id = "c", text = "Old", icon = "star", now = 1, of = 1, claimed = true },
		}
		one.go(function()
			one.kit("Screens/Quests").start({ quests = function() return list end, claim = function(id) claimed = id end })
		end)
		check("a quest that is ready puts its number on the button", one.find("Badge") ~= nil and one.reads("1"))
		show("Quests")
		check("the ready one stands first, the old one last", one.find("b").AbsolutePosition.Y < one.find("a").AbsolutePosition.Y and one.find("a").AbsolutePosition.Y < one.find("c").AbsolutePosition.Y)
		check("and can be claimed", one.press("Claim") and claimed == "b")
		stage.press(one.find("a"))
		stage.wait(0.25)
		check("what is not done says how much is left", one.reads("8 to go"))
		one.go(UI.close)
	end)

	part("gift", function()
		local gift = { day = 2, taken = false, next = nil }
		local days = {}
		for i = 1, 7 do
			days[i] = { icon = "coin", amount = i * 10 }
		end
		local took = 0
		one.go(function()
			one.kit("Screens/Daily").start({ days = days, state = function() return gift end, take = function() took += 1 end })
		end)
		show("Gift")
		check("the gift can be taken", one.press("Take it") and took == 1)
		gift = { day = 2, taken = true }
		one.go(one.kit("Screens/Daily").refresh)
		stage.wait(0.3)
		one.press("Take it")
		check("once a day", took == 1 and one.reads("Taken"))
		one.go(UI.close)
	end)

	part("codes", function()
		local sent = {}
		one.kit("Screens/Codes").start({ send = function(code) table.insert(sent, code) end })
		show("Codes")
		one.find("Search").Input.Text = " perch day "
		stage.wait(0.1)
		one.press("Use it")
		stage.wait(0.3)
		one.press("Use it")
		check("a code goes to the server once, without spaces, in capitals", #sent == 1 and sent[1] == "PERCHDAY")
		one.go(one.kit("Screens/Codes").answer, true, "50 coins!")
		check("the answer of the server is shown", one.reads("50 coins!"))
		one.find("Search").Input.Text = "again"
		stage.wait(0.3)
		one.press("Use it")
		stage.wait(6.5)
		check("a server that does not answer is not waited for", #sent == 2 and one.reads("No answer. Try again in a moment."))
		one.go(UI.close)
	end)

	part("trade", function()
		local left, ready = 0, nil
		local Trade = one.kit("Screens/Trade")
		Trade.start({ give = function(id) sold = id end, take = function() end, ready = function(is) ready = is end, leave = function() left += 1 end })
		local state = { partner = "Kai", have = fish, mine = {}, theirs = {}, iReady = false, theyReady = false }
		one.go(Trade.show, state)
		stage.wait(0.1)
		stage.press(one.find("f2"))
		check("a tap gives a thing", sold == "f2")
		one.press("Ready")
		check("nobody can be ready for nothing", ready == nil)
		state = table.clone(state)
		state.mine = { fish[2] }
		one.go(Trade.show, state)
		stage.wait(0.25)
		one.press("Ready")
		check("ready is told to the server", ready == true)
		state = table.clone(state)
		state.iReady = true
		one.go(Trade.show, state)
		stage.wait(0.25)
		one.press("NotReady")
		check("and can be taken back", ready == false)
		one.press("Close")
		check("closing leaves the trade", left == 1)
		one.go(Trade.show, state)
		one.go(Trade.hide, "Done", true)
		check("when the server ends it, nothing is left twice", left == 1 and one.reads("Done"))
	end)

	part("offers", function()
		local Offers = one.kit("Screens/Offers")
		check("chances that do not add up to 100 are refused at the start", not pcall(Offers.start, { offers = { { id = 9, kind = "product", name = "Box", about = "", icon = "chest", chances = { { name = "A", chance = 60 }, { name = "B", chance = 30 } } } } }))
		stage.prices[11] = 149
		one.go(Offers.start, { offers = {
			{ id = 11, kind = "pass", name = "Net", about = "Two at once", icon = "fish" }, { id = 12, kind = "product", name = "Party", about = "For all", icon = "music" },
			{ id = 13, kind = "product", name = "Chest", about = "Luck", icon = "chest", chances = { { name = "Rope", chance = 99 }, { name = "Crown", chance = 1 } } },
		} })
		show("Offers")
		stage.wait(0.5)
		check("the price comes from Roblox", one.reads(utf8.char(0xE002) .. " 149"))
		check("without an answer the button still works", one.reads("See price"))
		one.press("Buy")
		check("Roblox asks the player, not we", #stage.asked == 1 and stage.asked[1][1] == "pass" and stage.asked[1][2] == 11)
		stage.press(one.find("13"))
		stage.wait(0.25)
		check("before luck is sold its chances are shown", #stage.asked == 1 and (one.reads("1.00 %") or one.reads("1 %")) and one.reads("Crown"))
		one.go(UI.close)
		local strict = open({ size = { 844, 390 }, calm = true })
		strict.stage.policy.ArePaidRandomItemsRestricted = true
		strict.go(strict.kit("Screens/Offers").start, { offers = { { id = 13, kind = "product", name = "Chest", about = "Luck", icon = "chest", chances = { { name = "Rope", chance = 100 } } } } })
		strict.kit("Interface/Windows").asked()
		strict.go(strict.UI.open, "Offers")
		strict.stage.wait(0.3)
		check("where the law forbids it, luck is not offered", strict.find("13") == nil and strict.reads("Nothing is offered here"))
	end)

	part("round", function()
		local vote = nil
		local Vote = one.kit("Screens/Vote")
		one.go(Vote.show, { ends = stage.globals.workspace:GetServerTimeNow() + 9, vote = function(id) vote = id end, maps = { { id = "mill", name = "Mill", icon = "house" }, { id = "cave", name = "Cave", icon = "drop" } } })
		stage.wait(0.1)
		stage.press(one.find("cave"))
		one.go(Vote.count, { cave = 3 })
		check("a vote is sent and counted", vote == "cave" and one.reads("3"))
		one.go(Vote.hide)
		one.go(one.kit("Screens/Podium").show, { ends = stage.globals.workspace:GetServerTimeNow() + 2, places = { { name = "Kai", value = 5 } }, me = { place = 4, value = 1 } })
		check("the podium shows the best", UI.current() == "Podium" and one.reads("Kai"))
		stage.wait(2.3)
		check("and leaves by itself when the next round comes", UI.current() == nil)
	end)

	part("settings", function()
		local told, saved = {}, {}
		local quiet = open({ size = { 844, 390 }, calm = true, data = { settings = { music = 0.2, others = false } }, comfort = { set = function(name, value) told[name] = value end } })
		local Settings = quiet.kit("Screens/Settings")
		Settings.start({ save = function(id, value) saved[id] = value end })
		check("what the player chose last time holds, the rest is as usual", Settings.get("music") == 0.2 and Settings.get("others") == false and Settings.get("shake") == 1)
		check("sounds and effects are told", told.music == 0.2 and told.others == false and told.shake == 1)
		quiet.kit("Interface/Windows").asked()
		quiet.go(quiet.UI.open, "Settings")
		quiet.press("others")
		quiet.press("3")
		check("a change is told and saved at once", told.others == true and saved.others == true and told.shake == 0 and saved.shake == 0)
	end)

	part("talk", function()
		local moving = open({ size = { 667, 375 } })
		local Talk = moving.kit("Screens/Talk")
		local said, words = nil, "The perch are back! Will you bring me three?"
		moving.go(Talk.say, { name = "Marta", words = words, answers = { { text = "I will", press = function() said = "yes" end }, { text = "No" } } })
		moving.stage.wait(0.3)
		local label = moving.find("Message")
		check("the words come letter by letter", label.MaxVisibleGraphemes > 3 and label.MaxVisibleGraphemes < 20 and moving.find("I will") == nil)
		moving.press("Continue")
		check("a tap shows them all, and the answers", label.MaxVisibleGraphemes == -1 and moving.find("I will") ~= nil)
		moving.stage.wait(0.3)
		check("an answer ends the talk", moving.press("I will") and said == "yes" and moving.find("Message") == nil)
	end)

	part("guide", function()
		local Guide = one.kit("Guide")
		local seen, finished = {}, 0
		local spot = stage.globals.Vector3.new(4, 2, 0)
		local steps = { { id = "cast", text = "Cast", at = function() return spot end }, { id = "sell", text = "Sell two", of = 2 }, { id = "buy", text = "Buy a rod" } }
		local function guide(from)
			Guide.start({ steps = steps, from = from, saw = function(id) table.insert(seen, id) end, finished = function() finished += 1 end })
		end
		one.go(guide)
		check("the first step is said", one.reads("Cast") and Guide.step() == "cast")
		one.go(Guide.done, "buy")
		check("a step that is not due does not count", Guide.step() == "cast")
		one.go(Guide.done, "cast")
		one.go(Guide.done, "sell")
		check("a step with a number needs all of them", Guide.step() == "sell" and one.reads("1/2"))
		one.go(Guide.done, "sell")
		one.go(Guide.done, "buy")
		check("every step is reported once, then it is over", table.concat(seen, " ") == "cast sell buy" and finished == 1 and Guide.step() == nil and not one.reads("Buy a rod"))
		one.go(guide, "sell")
		check("who comes back goes on where he was", Guide.step() == "buy")
		one.data.steps = { cast = 4.2 }
		local dock = stage.globals.Instance.new("Part")
		dock.Name, dock.Parent = "Dock", stage.globals.workspace
		dock:AddTag("Zone")
		dock:SetAttribute("Name", "Dock")
		check("a place is found by its tag and name", Guide.mark("Zone", "Dock") == dock and Guide.mark("Zone", "Mill") == nil and Guide.mark("Zone") == dock)
		one.go(Guide.start, { follow = "steps", steps = steps })
		check("the guide begins with the first step the save does not know", Guide.step() == "sell")
		one.change("steps", { cast = 4.2, sell = 30 })
		check("and goes on when the server notes a step", Guide.step() == "buy" and one.reads("Buy a rod"))
		one.change("steps", { cast = 4.2, sell = 30, buy = 50 })
		check("until nothing is left", Guide.step() == nil)
		one.go(Guide.to, nil)
	end)

	part("loading", function()
		local first = open({ size = { 844, 390 }, bare = true })
		local Loading = first.kit("Loading")
		local free, saved = false, false
		Loading.add("Your save", function(report)
			report(0.5)
			while not saved do
				first.stage.globals.task.wait()
			end
		end)
		local done = false
		first.stage.clock:spawn(function()
			Loading.run(Ui.style("island"), { title = "Little Island", line = "Fish" })
			done = true
		end)
		first.stage.wait(1)
		local fill = first.find("Fill")
		local at = fill.Size.X.Scale
		check("the bar shows what has really come", at > 0.5 and at < 1 and first.reads("Your save") and not done)
		first.stage.wait(12)
		check("a save is never skipped", not done and first.find("Skip") == nil and fill.Size.X.Scale >= at)
		saved = true
		first.stage.wait(1)
		check("then the way is free", done and first.find("Title") == nil and not free)
	end)
end, {
	{ "a second tap on the chosen card is dead", "Choice", "Basic.hint(one)", "local _ = one", "shop" },
	{ "too dear things can be bought", "Choice", "elseif missing > 0 then", "elseif false then", "shop" },
	{ "a trade for nothing can be confirmed", "Trade", "enabled = not nothing", "enabled = true", "trade" },
	{ "the shop does not see new money", "Shop", "have = now or 0", "local _ = now", "shop" },
	{ "a taken gift can be taken again", "Daily", "enabled = not state.taken", "enabled = true", "gift" },
	{ "a code is sent twice", "Codes", "				rest(true)\n", "", "codes" },
	{ "a silent server blocks the field for ever", "Codes", "task.delay(6,", "task.delay(600,", "codes" },
	{ "wrong chances are sold", "Offers", "if math.abs(sum - 100) > 0.01 then", "if false then", "offers" },
	{ "luck is sold where it is forbidden", "Offers", "if not offer.chances or lucky then", "if true then", "offers" },
	{ "luck is sold without its chances", "Offers", "	if offer.chances then\n		d.inside", "	if false then\n		d.inside", "offers" },
	{ "a trade that ended is left once more", "Trade", "			if not silent then", "			if true then", "trade" },
	{ "any step counts", "Guide", "if not p or not step or step.id ~= id then", "if not p or not step then", "guide" },
	{ "old players see the start again", "Guide", "		if step.id == done then", "		if false then", "guide" },
	{ "the guide forgets what the save knows", "Guide", "if not done[step.id] then", "if true then", "guide" },
	{ "the podium stays", "Podium", "if Windows.current() == \"Podium\" then", "if false then", "round" },
	{ "a missing save is skipped", "Loading", "if hard == 0 and os.clock() - begin", "if os.clock() - begin", "loading" },
})

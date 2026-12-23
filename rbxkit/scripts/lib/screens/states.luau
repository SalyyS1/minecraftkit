--!strict
-- The windows of the kit on their other days: loading, empty, too expensive, full, refused, one entry, fifty, long words. For rbx screens
-- --kit --states. Never part of a game. The names are WINDOW-STATE; the good day of each window stands in stories.luau.
local Bag = require("@game/ReplicatedStorage/Kit/Client/Screens/Bag")
local Board = require("@game/ReplicatedStorage/Kit/Client/Screens/Board")
local Codes = require("@game/ReplicatedStorage/Kit/Client/Screens/Codes")
local Daily = require("@game/ReplicatedStorage/Kit/Client/Screens/Daily")
local Offers = require("@game/ReplicatedStorage/Kit/Client/Screens/Offers")
local Podium = require("@game/ReplicatedStorage/Kit/Client/Screens/Podium")
local Quests = require("@game/ReplicatedStorage/Kit/Client/Screens/Quests")
local Shop = require("@game/ReplicatedStorage/Kit/Client/Screens/Shop")
local Basic = require("@game/ReplicatedStorage/Kit/Client/Interface/Basic")
local Core = require("@game/ReplicatedStorage/Kit/Client/Interface/Core")
local Settings = require("@game/ReplicatedStorage/Kit/Client/Screens/Settings")
local Spectate = require("@game/ReplicatedStorage/Kit/Client/Screens/Spectate")
local Talk = require("@game/ReplicatedStorage/Kit/Client/Screens/Talk")
local Trade = require("@game/ReplicatedStorage/Kit/Client/Screens/Trade")
local Vote = require("@game/ReplicatedStorage/Kit/Client/Screens/Vote")
local UI = require("@game/ReplicatedStorage/Kit/Client/UI")
local Windows = require("@game/ReplicatedStorage/Kit/Client/Interface/Windows")

local LIST: { { name: string, show: () -> () } } = {}
local function add(name: string, show: () -> ())
	table.insert(LIST, { name = name, show = show })
end
local function open(name: string)
	Windows.asked()
	UI.open(name)
end
-- Presses a button of the open window by its name.
local function press(name: string)
	for _, one in Core.layer("Windows"):GetDescendants() do
		if one.Name == name and one:IsA("GuiButton") then
			Basic.tap(one)
			return
		end
	end
end
-- The save of the player does not come.
local function late()
	Core.lend("MyData", { ready = function() return false end, get = function() return nil end, watch = function() return function() end end })
end
local function wait(): any
	return coroutine.yield()
end

local ROD = { id = "rod2", name = "Willow Rod", about = "Reaches the deep water", price = 120, icon = "rod", rarity = "uncommon" }
local LONG = "Grandfather's Unbreakable Deep Sea Fishing Rod"
local function goods(many: number): { any }
	local list = {}
	for i = 1, many do
		table.insert(list, { id = `thing{i}`, name = `Willow Rod {i}`, about = "Reaches the deep water", price = 40 * i * i, icon = if i % 3 == 0 then "boat" elseif i % 2 == 0 then "bag" else "rod", rarity = (i - 1) % 5 + 1 })
	end
	return list
end
local function shop(list: { any }, more: any?)
	local plan: any = { title = "Fish Stall", money = { key = "coins", icon = "coin" }, goods = list, owned = function(id: string) return id == "thing2" end, buy = function() return true end }
	for key, value in more or {} do
		plan[key] = value
	end
	Shop.start(plan)
	open("Shop")
end
add("shop-one", function() shop({ ROD }) end)
add("shop-fifty", function() shop(goods(50)) end)
add("shop-none", function() shop({}, { empty = { icon = "boat", text = "Sold out", note = "The next boat comes at noon." } }) end)
add("shop-long", function()
	shop({ { id = "a", name = LONG, about = "Reaches the deepest water behind the old lighthouse, even in a storm", price = 1250000, icon = "rod", rarity = "legend" }, { id = "b", name = "Net", about = "Ten at once", price = 1, icon = "grid", rarity = "common" }, { id = "c", name = "Boat", price = 700, icon = "boat", rarity = "rare", locked = "Level 25" } }, { title = "Everything For Fishing" })
end)

local FEW = {
	{ id = "rod", name = "Willow Rod", about = "Reaches the deep water.", price = 120, icon = "rod" }, { id = "boat", name = "Rowing Boat", about = "Leave the beach at last.", price = 2400, icon = "boat" },
	{ id = "bell", name = "Harbour Bell", about = "Calls Marta from anywhere.", price = 90, icon = "bell", new = true }, { id = "map", name = "Torn Map", price = 800, icon = "map", locked = "Level 8" },
}
local MARTA = { id = "marta", name = "Marta", icon = "person" }
local function choose(id: string) -- as if somebody had tapped it
	Shop.choose(id)
end
add("shop-few", function() shop(FEW) end)
add("shop-dear", function()
	shop(FEW)
	choose("boat")
end)
add("shop-locked", function()
	shop(FEW)
	choose("map")
end)
add("shop-compare", function()
	shop({ { id = "rod", name = "Willow Rod", about = "Reaches the deep water.", price = 120, icon = "rod", heads = { { id = "a", name = "", icon = "hammer" }, { id = "b", name = "", icon = "rod" } }, facts = { { "Reach", "10", "22", "b" }, { "Reload", "7 s", "9 s", "a" }, { "Room", "3", "3" } } }, FEW[2], FEW[3] })
end)
add("shop-waits", function()
	shop({ FEW[1], FEW[2] }, { buy = wait })
	press("Buy")
end)
add("shop-refused", function()
	shop({ { id = "net", name = "Wide Net", about = "Ten at once.", price = 60, icon = "grid" }, FEW[2], FEW[3] }, { keeper = MARTA, buy = function() return false, "Your boat is full. Bring me the fish first, then we talk." end })
	press("Buy")
end)
add("shop-loading", function()
	late()
	shop(FEW)
end)

local function bag(items: { any }, more: any?)
	local plan: any = { title = "Your basket", items = function() return items end, room = 20, actions = { { text = "Sell for 40", icon = "coin", press = wait } } }
	for key, value in more or {} do
		plan[key] = value
	end
	plan.room = plan.room or nil
	Bag.start(plan)
	open("Bag")
end
local function fish(many: number): { any }
	local list = {}
	for i = 1, many do
		table.insert(list, { id = `fish{i}`, name = "Silver Perch", icon = "fish", rarity = (i - 1) % 5 + 1, about = "Marta pays 40 coins for it." })
	end
	return list
end
add("bag-none", function() bag({}, { empty = { icon = "fish", text = "No fish yet", note = "The perch bite at the dock.", button = { text = "Show me", icon = "pin", press = function() end } } }) end)
add("bag-loading", function()
	late()
	bag(fish(3), { key = "fish" })
end)
add("bag-looks", function() -- a rack of looks: worn, new, and how each locked one is earned
	bag({ { id = "a", name = "Plain leather", icon = "shirt", worn = true }, { id = "b", name = "Cabbage leaf", icon = "shirt", new = true, about = "Fern made it for you." }, { id = "c", name = "Fog", icon = "shirt", locked = "Win a night with fog" }, { id = "d", name = "Old Keep", icon = "shirt", locked = "Win ten nights" }, { id = "e", name = "Mule kick", icon = "shirt", locked = "Win five nights" }, { id = "f", name = "Rye stripe", icon = "shirt" } }, { title = "Strap Rack", room = false, actions = { { text = "Wear it", press = wait, when = function(item) return not item.worn end } } })
	Bag.choose("c")
end)
add("bag-one", function()
	bag(fish(1))
	Bag.choose("fish1")
end)
add("bag-full", function() bag(fish(20), { full = "Marta buys them at the harbour." }) end)

add("quests-none", function()
	Quests.start({ quests = function() return {} end, claim = function() end, next = workspace:GetServerTimeNow() + 5400 })
	open("Quests")
end)
add("quests-long", function()
	Quests.start({ claim = function() end, quests = function() return { { id = "a", text = "Bring five eggs of the grey heron back to the nest behind the reeds before dark", icon = "egg", now = 12500, of = 250000, reward = { icon = "coin", amount = 1200000 } } } end })
	open("Quests")
end)
add("daily-taken", function()
	Daily.start({ take = function() end, state = function() return { day = 3, taken = true, next = workspace:GetServerTimeNow() + 30000 } end, days = { { icon = "coin", amount = 50, name = "coins" }, { icon = "coin", amount = 80, name = "coins" }, { icon = "gem", amount = 2, name = "gems" }, { icon = "coin", amount = 150, name = "coins" }, { icon = "luck", text = "Luck, 1 h" }, { icon = "gem", amount = 5, name = "gems" }, { icon = "chest", text = "Old chest" } } })
	open("Gift")
end)
add("daily-loading", function()
	late()
	Daily.start({ key = "daily", take = function() end, state = function() return { day = 1, taken = false } end, days = { { icon = "coin", amount = 50 } } })
	open("Gift")
end)
add("codes-right", function()
	Codes.start({ send = function() end })
	open("Codes")
	Codes.answer(true, "50 coins and a red net. Look into your basket.")
end)
add("codes-wrong", function()
	Codes.start({ where = "New codes stand on our group page.", send = function() end })
	open("Codes")
	Codes.answer(false, "This code was used up on Friday. A new one comes this week.")
end)
local function board(rows: (string) -> { any }, me: any)
	Board.start({ boards = { { name = "coins", text = "Richest", icon = "coin" }, { name = "fish", text = "Most fish", icon = "fish" } }, rows = rows, me = function() return me end })
	open("Board")
end
add("board-none", function() board(function() return {} end, { value = 12 }) end)
add("board-failed", function() board(function() error("the store does not answer", 0) end, { value = 12 }) end)
add("board-loading", function() board(wait, { value = 12 }) end)
add("board-near", function() board(function() return { { name = "Mia", value = 900 }, { name = "BoatBuilderBenjamin", value = 860 }, { name = "Kai", value = 610 } } end, { place = 4, value = 604 }) end)
add("offers-none", function()
	Offers.start({ offers = {} })
	open("Offers")
end)
add("podium-none", function() Podium.show({ places = {}, me = { place = 1, value = 0, gained = { icon = "coin", amount = 5 } } }) end)
add("podium-one", function() Podium.show({ places = { { name = "Jonna_04", value = 32 } }, unit = "fish", me = { place = 1, value = 32, gained = { icon = "coin", amount = 100 } } }) end)
add("talk-long", function()
	Talk.say({ name = "The Keeper of the Old Lamp", icon = "person", words = "When the fog comes, and it always comes, stay where you can see my lamp. Whoever sees two lights walks to the wrong one.", answers = { { text = "I will stay near you" }, { text = "What two lights are those?" }, { text = "I am not afraid" }, { text = "Good night, old man" } } })
end)

add("talk-pages", function()
	Talk.say({ name = "Marta", icon = "person", words = "My family has sold fish here since there was a harbour to sell it in. My grandmother had the stall by the lamp. She never said one word about the eels, and I would not ask her again.", answers = { { text = "What about the eels?" }, { text = "Good night" } } })
	Talk.skip()
end)
add("talk-only", function()
	Talk.say({ name = "Marta", icon = "person", words = "Come back when the storm is over." })
	Talk.skip()
end)
local THINGS = { { id = "a", name = "Golden Carp", icon = "fish", rarity = "legend" }, { id = "b", name = "Somebody's Very Old Boot", icon = "boot", rarity = "common", count = 12000 }, { id = "c", name = "Mud Pearl", icon = "gem", rarity = "epic" } }
local function trade(state: any)
	Trade.start({ give = function() end, take = function() end, ready = function() end, leave = function() end })
	Trade.show(state)
end
add("trade-none", function() trade({ partner = "Kai", have = {}, mine = {}, theirs = {}, iReady = false, theyReady = false }) end)
add("trade-changed", function()
	trade({ partner = "BoatBuilderBenjamin", have = THINGS, mine = { THINGS[1] }, theirs = { THINGS[2] }, iReady = true, theyReady = false })
	Trade.show({ partner = "BoatBuilderBenjamin", have = THINGS, mine = { THINGS[1] }, theirs = {}, iReady = false, theyReady = false })
end)
add("trade-swaps", function() trade({ partner = "Kai", have = THINGS, mine = { THINGS[1], THINGS[2] }, theirs = { THINGS[3], THINGS[2] }, iReady = true, theyReady = true, ends = workspace:GetServerTimeNow() + 4 }) end)
add("vote-mine", function()
	Vote.show({ ends = workspace:GetServerTimeNow() + 14, vote = function() end, maps = { { id = "harbour", name = "The Old Harbour in the Fog", about = "Narrow piers", icon = "boat" }, { id = "mill", name = "Windmill Hill", about = "Long sight lines", icon = "house" } } })
	press("harbour")
	Vote.count({ harbour = 12, mill = 9 })
end)
add("podium-titles", function()
	Podium.show({ title = "Good morning!", unit = "loaves are safe", places = { { name = "Mia", value = 640 }, { name = "Kai", value = 300 } }, me = { value = 14, best = 11, gained = { icon = "coin", amount = 40 }, line = "All six lamps are out." },
		titles = { { title = "Most carried", name = "Mia", text = "640 steps" }, { title = "Best throw", name = "TidewalkerTom", text = "31 steps far" }, { title = "Saved the bread", name = "Kai", text = "6 loaves" } },
		again = { text = "Again", press = function() end }, home = { text = "Home", press = function() end } })
end)
add("settings-changed", function()
	Core.lend("MyData", { ready = function() return true end, get = function() return nil end, watch = function(_: string, see: (any, any) -> ())
		see({ music = 0.2, shake = 0, others = false }, nil)
		return function() end
	end })
	Settings.start({ leave = { text = "Leave the round", press = function() end } })
	open("Settings")
end)
add("spectate-none", function() Spectate.start({ players = function() return {} end, leave = function() end }) end)
add("ask-danger", function() UI.ask({ title = "Tear it down?", first = "Your bakery is gone then", text = "You get 60 coins back. The oven, the shelf and the sign cannot be put up again without buying them anew.", yes = "Hold to tear down", no = "Keep it", danger = true, icon = "house" }) end)
add("ask-offline", function() UI.ask({ title = "No connection", first = "You are not online.", text = "Your fish and coins are safe. Check your internet, then try again.", yes = "Try again", icon = "alert", only = true }) end)
add("hud-long", function()
	UI.hud({ money = { { key = "coins", icon = "coin", value = 12400000 }, { key = "gems", icon = "gem", value = 99900 } }, buttons = { { name = "Inventory", icon = "bag" }, { name = "Quests", icon = "quest" } }, goal = { text = "Bring all five eggs to the grey heron", icon = "egg", now = 2, of = 5 } })
	UI.friends({ { name = "BoatBuilderBenjamin", icon = "hammer" }, { name = "Mia" } })
end)

return LIST

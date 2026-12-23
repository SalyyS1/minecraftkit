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
local Talk = require("@game/ReplicatedStorage/Kit/Client/Screens/Talk")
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

local function bag(items: { any }, more: any?)
	local plan: any = { title = "Your basket", items = function() return items end, room = 20, actions = { { text = "Sell for 40", icon = "coin", press = wait } } }
	for key, value in more or {} do
		plan[key] = value
	end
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
	Daily.start({ take = function() end, state = function() return { day = 3, taken = true, next = workspace:GetServerTimeNow() + 30000 } end, days = { { icon = "coin", amount = 50 }, { icon = "coin", amount = 80 }, { icon = "gem", amount = 2 }, { icon = "coin", amount = 150 }, { icon = "luck", text = "Luck, 1 h" }, { icon = "gem", amount = 5 }, { icon = "chest", text = "Old chest" } } })
	open("Gift")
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

return LIST

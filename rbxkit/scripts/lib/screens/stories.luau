--!strict
-- Every screen of the kit with sample content, for pictures and checks. Never part of a game.
-- Drawn by r-interface as a story, or calculated by numbers.luau on the stage.

local Bag = require("@game/ReplicatedStorage/Kit/Client/Screens/Bag")
local Board = require("@game/ReplicatedStorage/Kit/Client/Screens/Board")
local Codes = require("@game/ReplicatedStorage/Kit/Client/Screens/Codes")
local Core = require("@game/ReplicatedStorage/Kit/Client/Interface/Core")
local Daily = require("@game/ReplicatedStorage/Kit/Client/Screens/Daily")
local Guide = require("@game/ReplicatedStorage/Kit/Client/Guide")
local Icons = require("@game/ReplicatedStorage/Kit/Client/Icons")
local Loading = require("@game/ReplicatedStorage/Kit/Client/Loading")
local Offers = require("@game/ReplicatedStorage/Kit/Client/Screens/Offers")
local Podium = require("@game/ReplicatedStorage/Kit/Client/Screens/Podium")
local Portrait = require("@game/ReplicatedStorage/Kit/Client/Portrait")
local Quests = require("@game/ReplicatedStorage/Kit/Client/Screens/Quests")
local Shared = require("@game/ReplicatedStorage/ScreensShared")
local Settings = require("@game/ReplicatedStorage/Kit/Client/Screens/Settings")
local Shop = require("@game/ReplicatedStorage/Kit/Client/Screens/Shop")
local Spectate = require("@game/ReplicatedStorage/Kit/Client/Screens/Spectate")
local States = require("@game/ReplicatedStorage/ScreensStates")
local Style = require("@game/ReplicatedStorage/Shared/Config/Style")
local Talk = require("@game/ReplicatedStorage/Kit/Client/Screens/Talk")
local Trade = require("@game/ReplicatedStorage/Kit/Client/Screens/Trade")
local UI = require("@game/ReplicatedStorage/Kit/Client/UI")
local Vote = require("@game/ReplicatedStorage/Kit/Client/Screens/Vote")
local World = require("@game/ReplicatedStorage/Kit/Client/Screens/World")
local Windows = require("@game/ReplicatedStorage/Kit/Client/Interface/Windows")

local Stories = {}

-- A player with some progress; watch() remembers who listens so that a story can change a value.
local values: { [string]: any } = { coins = 1284, gems = 37, bag = {}, level = 4 }
local watchers: { [string]: { (any, any) -> () } } = {}
local MyData = {
	ready = function(): boolean
		return true
	end,
	get = function(key: string): any
		return values[key]
	end,
	watch = function(key: string, see: (any, any) -> ()): () -> ()
		watchers[key] = watchers[key] or {}
		table.insert(watchers[key], see)
		task.spawn(see, values[key], nil)
		return function() end
	end,
}

local GOODS = {
	{ id = "willow", name = "Willow Rod", about = "Reaches the deep water", price = 120, icon = "rod", rarity = "uncommon" },
	{ id = "basket", name = "Big Basket", about = "Room for 20 more fish", price = 480, icon = "bag", rarity = "common" },
	{ id = "lamp", name = "Night Lamp", about = "Eels come to the light", price = 950, icon = "sun", rarity = "rare" },
	{ id = "boat", name = "Old Rowing Boat", about = "Leave the beach at last", price = 2400, icon = "boat", rarity = "epic" },
	{ id = "bell", name = "Harbour Bell", about = "Calls Marta from anywhere", price = 90, icon = "bell", rarity = "common" },
	{ id = "map", name = "Torn Map", about = "Half of a way to something", price = 15000, icon = "map", rarity = "legend", locked = "Level 8" },
	{ id = "boots", name = "Rubber Boots", about = "Walk through the reeds", price = 300, icon = "boot", rarity = "uncommon" },
}

local FISH = {
	{ "perch", "Silver Perch", "fish", "common" }, { "carp", "Golden Carp", "fish", "legend" }, { "eel", "Marsh Eel", "fish", "rare" }, { "boot", "Somebody's Boot", "boot", "common" },
	{ "snail", "River Snail", "stone", "uncommon" }, { "leafy", "Lily Leaf", "leaf", "common" }, { "pearl", "Mud Pearl", "gem", "epic" }, { "key", "Rusty Key", "key", "rare" },
	{ "egg", "Heron Egg", "egg", "uncommon" }, { "shell", "Bell Shell", "bell", "uncommon" }, { "bottle", "Letter in a Bottle", "potion", "epic" }, { "clover", "Four Leaves", "luck", "rare" },
}
local function basket(many: number): { any }
	local list = {}
	for i = 1, many do
		local fish = FISH[(i - 1) % #FISH + 1]
		table.insert(list, { id = `{fish[1]}{i}`, name = fish[2], icon = fish[3], rarity = fish[4], count = if i % 3 == 0 then i * 7 else 1, about = "Marta pays 40 coins for it.", tab = if fish[3] == "fish" then "fish" else "rest", worn = i == 2 })
	end
	return list
end
local PLAYERS = { "Mia", "TidewalkerTom", "Jonna_04", "Kai", "PercyThePike", "Lotte", "BoatBuilderBen", "Ines", "OldPikeFan", "Noor", "sam_sails", "Wim" }
local function ranks(): { any }
	local rows = {}
	for i, name in PLAYERS do
		table.insert(rows, { name = name, userId = -i, value = math.floor(912000 / i ^ 1.4) })
	end
	return rows
end

local function hud()
	UI.hud({
		money = { { key = "coins", icon = "coin", add = function() end }, { key = "gems", icon = "gem" } },
		buttons = {
			{ name = "Shop", icon = "shop", key = "B" }, { name = "Bag", icon = "bag", key = "G" }, { name = "Quests", icon = "quest" }, { name = "Gift", icon = "gift" },
		},
		goal = { text = "Catch three fish for Marta", icon = "fish", now = 1, of = 3 },
	})
	UI.dot("Gift", true)
end

local LIST: { { name: string, show: () -> () } } = {
	{ name = "hud", show = hud },
	{ name = "shop", show = function()
		hud()
		Shop.start({
			title = "Fish Stall", money = { key = "coins", icon = "coin" }, goods = GOODS, keeper = { id = "marta", name = "Marta", icon = "person" },
			owned = function(id: string) return id == "basket" end, buy = function() end,
		})
		Windows.asked()
		UI.open("Shop")
	end },
	{ name = "messages", show = function()
		hud()
		UI.toast("A silver perch! 40 coins", "gain")
		UI.toast("Your basket is full", "bad")
		UI.toast("Marta is waiting at the dock", "info")
		UI.banner({ title = "Storm is coming", text = "Bring your boat home", seconds = 30 })
	end },
	{ name = "ask", show = function()
		hud()
		UI.ask({ title = "Sell all fish?", first = "12 fish for 340 coins", text = "The golden carp stays in your basket.", yes = "Sell 12", no = "Keep them", icon = "fish" })
	end },
	{ name = "bag", show = function()
		hud()
		Bag.start({
			title = "Your basket", items = function() return basket(500) end, room = 600,
			tabs = { { name = "all", text = "All" }, { name = "fish", text = "Fish" }, { name = "rest", text = "Finds" } },
			actions = { { text = "Sell", price = { icon = "coin", text = "40" }, kind = "good", press = function() end }, { text = "Give away", press = function() end } },
		})
		Windows.asked()
		UI.open("Bag")
		Bag.choose("carp2") -- as if somebody had tapped the second thing
	end },
	{ name = "settings", show = function()
		Settings.start()
		Windows.asked()
		UI.open("Settings")
	end },
	{ name = "quests", show = function()
		hud()
		Quests.start({ claim = function() end, quests = function()
			return {
				{ id = "a", text = "Catch three perch for Marta", icon = "fish", now = 3, of = 3, reward = { icon = "coin", amount = 120, name = "coins" } },
				{ id = "b", text = "Find the wreck behind the reeds", icon = "map", now = 0, of = 1, reward = { icon = "gem", amount = 5, name = "gems" } },
				{ id = "c", text = "Sail 2,000 studs", icon = "boat", now = 1420, of = 2000, reward = { icon = "coin", amount = 300, name = "coins" } },
				{ id = "d", text = "Play with a friend", icon = "friend", now = 1, of = 1, claimed = true },
				{ id = "e", text = "Bring five eggs back to the heron", icon = "egg", now = 2, of = 5, reward = { icon = "luck", amount = 1 } },
			}
		end })
		Windows.asked()
		UI.open("Quests")
	end },
	{ name = "daily", show = function()
		hud()
		Daily.start({
			take = function() end, state = function() return { day = 3, taken = false } end,
			days = { { icon = "coin", amount = 50, name = "coins" }, { icon = "coin", amount = 80, name = "coins" }, { icon = "gem", amount = 2, name = "gems" }, { icon = "coin", amount = 150, name = "coins" }, { icon = "luck", text = "Luck, 1 h" }, { icon = "gem", amount = 5, name = "gems" }, { icon = "chest", text = "Tide chest" } },
		})
		Windows.asked()
		UI.open("Gift")
	end },
	{ name = "codes", show = function()
		hud()
		Codes.start({ where = "New codes stand on our group page, one each Friday.", send = function() end })
		Windows.asked()
		UI.open("Codes")
	end },
	{ name = "board", show = function()
		hud()
		Board.start({
			boards = { { name = "coins", text = "Richest", icon = "coin" }, { name = "fish", text = "Most fish", icon = "fish" } },
			rows = ranks, me = function() return { place = 41, value = 1284 } end,
		})
		Windows.asked()
		UI.open("Board")
	end },
	{ name = "trade", show = function()
		hud()
		Trade.start({ give = function() end, take = function() end, ready = function() end, leave = function() end })
		local all = basket(12)
		Trade.show({ partner = "Jonna_04", have = all, mine = { all[2], all[8] }, theirs = { all[7], all[12], all[9] }, iReady = false, theyReady = true })
	end },
	{ name = "offers", show = function()
		hud()
		Offers.start({ offers = {
			{ id = 1, kind = "pass", name = "Second Net", about = "Two casts at once, for ever", icon = "fish", gives = { "Works in every place", "Stays after a new start" } },
			{ id = 2, kind = "pass", name = "Captain's Coat", about = "A blue coat with brass buttons", icon = "shirt", gives = { "Only a look", "Others see it too" } },
			{ id = 3, kind = "product", name = "Harbour Party", about = "Music and lights for all, 10 minutes", icon = "music" },
		}, owned = function(id: number) return id == 2 end })
		Windows.asked()
		UI.open("Offers")
	end },
	{ name = "chances", show = function()
		hud()
		Offers.look({ id = 4, kind = "product", name = "Tide Chest", about = "", icon = "chest", chances = {
			{ name = "Rope and hooks", chance = 60, icon = "link", rarity = "common" }, { name = "Lantern", chance = 25, icon = "sun", rarity = "uncommon" }, { name = "Heron feather", chance = 11.5, icon = "leaf", rarity = "rare" },
			{ name = "Old captain's hat", chance = 3.42, icon = "hat", rarity = "epic" }, { name = "Golden rod", chance = 0.08, icon = "rod", rarity = "legend" },
		} }, nil, function() end)
	end },
	{ name = "vote", show = function()
		Vote.show({ ends = workspace:GetServerTimeNow() + 14, vote = function() end, maps = {
			{ id = "harbour", name = "Old Harbour", about = "Narrow piers", icon = "boat" }, { id = "mill", name = "Windmill Hill", about = "Long sight lines", icon = "house" }, { id = "caves", name = "Tidal Caves", about = "Water rises", icon = "drop" },
		} })
		Vote.count({ harbour = 4, mill = 2, caves = 5 })
	end },
	{ name = "spectate", show = function()
		hud()
		Spectate.start({ players = function() return { game:GetService("Players").LocalPlayer } end, leave = function() end })
	end },
	{ name = "podium", show = function()
		Podium.show({
			ends = workspace:GetServerTimeNow() + 21, unit = "fish", places = { { name = "Jonna_04", value = 32 }, { name = "Kai", value = 27 }, { name = "PercyThePike", value = 11 } },
			me = { place = 5, value = 8, best = 6, gained = { icon = "coin", amount = 40 } },
		})
	end },
	{ name = "talk", show = function()
		hud()
		Talk.say({ name = "Marta", icon = "fish", words = "The perch are back! Will you bring me three before the storm?", answers = { { text = "I will" }, { text = "What storm?" }, { text = "Not today" } } })
		Talk.skip()
	end },
	{ name = "together", show = function() -- the HUD with friends and the line of the moment
		UI.hud({ money = { { key = "coins", icon = "coin", word = "coins" } }, buttons = { { name = "Shop", icon = "shop", key = "B" }, { name = "Bag", icon = "bag", key = "G" } }, goal = { text = "Carry the tower to the road", icon = "flag" } })
		UI.friends({ { name = "Mia", icon = "house", text = "Soup Tower" }, { name = "TidewalkerTom", icon = "hammer" }, { name = "Kai" }, { name = "Lotte", icon = "bag" }, { name = "Ines", icon = "axe" } })
	end },
	{ name = "fight", show = function()
		UI.hud({
			bars = { { name = "Health", icon = "heart", color = "bad", value = 0.7 }, { name = "Breath", icon = "drop", color = "second", value = 0.45 } }, money = { { key = "coins", icon = "coin" } },
			timer = { seconds = 9 },
		})
		World.boss({ name = "Old Pike", value = 0.62, marks = { 0.33, 0.66 } })
		local bar = UI.hotbar({ slots = 5, chosen = 1, items = { { icon = "rod" }, { icon = "bomb", count = 3 }, { icon = "apple", count = 12 }, { icon = "axe", wait = 0.6 } }, pick = function() end })
		bar.AnchorPoint, bar.Position, bar.Parent = Vector2.new(0.5, 1), UDim2.new(0, UI.dock(), 1, -8), UI.layer("Hud")
		UI.jump("-24", Vector2.new(520, 200), "bad")
	end },
	{ name = "portraits", show = function() -- one light, one cut, six moods
		local ground = Core.make("Frame", { Name = "Portraits", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", Parent = UI.layer("Cover") })
		for row, id in { "postcat", "gull", "teapot", "potling", "snuff", "plim", "grumbolt", "tray", "dora", "sulk", "doorram", "wader" } do
			local left, y = if row > 6 then 356 else 8, 8 + (row - 1) % 6 * 58
			for column, mood in Portrait.moods do
				local face = Portrait.make(id, { mood = mood, size = 54, ground = Core.color("line") }) :: Frame
				face.Position, face.Parent = UDim2.fromOffset(left + (column - 1) * 57, y), ground
			end
		end
	end },
	{ name = "guide", show = function()
		hud()
		Guide.to(UI.layer("Hud"):FindFirstChild("Bag", true) :: any, "Open your basket", "bag")
	end },
	{ name = "loading", show = function()
		local screen = Loading.show(Style, { title = "Little Island", line = "Fish, sell, sail further" })
		screen.step("Your save", 0.62)
	end },
	{ name = "signs", show = function()
		-- what hangs in the world, laid flat for the picture
		local ground = Core.make("Frame", { Name = "Signs", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "#5E8C6A", Parent = UI.layer("Windows") })
		local part = Instance.new("Part")
		local function flat(gui: any, x: number, y: number, w: number, h: number)
			local box = UI.box(w, h, { Name = gui.Name, Position = UDim2.fromOffset(x, y), Parent = ground })
			for _, child in gui:GetChildren() do
				if child:IsA("GuiObject") then
					child.Parent = box
				end
			end
		end
		flat(World.plate(part, { name = "Marta", title = "Fishmonger", icon = "fish" }), 20, 10, 200, 62)
		flat(World.plate(part, { name = "Reed Crab", health = 0.4 }), 20, 90, 200, 62)
		flat(World.price(part, { icon = "coin", price = 120 }), 60, 170, 120, 40)
		flat(Board.wall(part, { title = "Best catch today", icon = "fish", rows = ranks() }), 260, 6, 520, 330)
	end },
	{ name = "icons", show = function()
		local ground = Core.make("Frame", { Name = "Icons", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", Parent = UI.layer("Cover") })
		for i, name in Icons.names() do
			local column, line = (i - 1) % 17, (i - 1) // 17
			local x, y = 10 + column * 51, 66 + line * 48
			UI.icon(name, 30).Parent = UI.box(30, 30, { Name = name, Position = UDim2.fromOffset(x, y), Parent = ground })
			UI.text(name, { size = 9, props = { Position = UDim2.fromOffset(x, y + 31) } }).Parent = ground
		end
	end },
	{ name = "parts", show = function()
		local ground = Core.make("Frame", { Name = "Parts", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", Parent = UI.layer("Windows") }, { UI.pad(10, 14) })
		local function row(name: string, y: number, children: { any })
			UI.box(nil, 58, { Name = name, Position = UDim2.fromOffset(0, y), Parent = ground }, { UI.row("across", 12), children })
		end
		row("Buttons", 0, {
			UI.button({ text = "Buy", price = { icon = "coin", text = "120" }, width = 170 }), UI.button({ text = "Later", kind = "plain", width = 110 }), UI.button({ text = "316 more", enabled = false, width = 130 }),
			UI.button({ text = "Delete", kind = "bad", width = 110 }), UI.button({ text = `{utf8.char(0xE002)} 149`, kind = "robux", width = 120 }),
		})
		row("Small", 62, {
			UI.iconButton({ icon = "shop", text = "Shop" }), UI.iconButton({ icon = "bag", text = "Bag" }), UI.iconButton({ icon = "cross", kind = "plain", size = 44 }),
			UI.switch({ on = true }), UI.switch({ on = false }), UI.slider({ value = 0.6, width = 170 }), UI.ring({ value = 0.7, text = "7s" }), UI.counter({ icon = "coin", value = 12850 }), UI.timer({ seconds = 75 }),
		})
		row("Bars", 124, {
			UI.bar({ value = 0.62, text = "62/100", width = 200, height = 20 }), UI.bar({ value = 0.3, color = "bad", icon = "heart", width = 150 }), UI.search({ hint = "Search your bag", width = 220 }),
		})
		row("Tabs", 176, { UI.tabs({ list = { { name = "rods", text = "Rods", icon = "rod" }, { name = "boats", text = "Boats", icon = "boat" }, { name = "hats", text = "Hats", icon = "hat" } }, change = function() end }) })
		local bar = UI.hotbar({ slots = 6, chosen = 2, items = { { icon = "rod" }, { icon = "bomb", count = 3 }, { icon = "apple", count = 12 }, { icon = "axe", wait = 0.6 } }, pick = function() end })
		row("Hotbar", 236, { bar, UI.hold({ text = "Delete", icon = "trash", done = function() end }) })
	end },
}

for _, one in States do
	table.insert(LIST, one)
end

function Stories.names(): { string }
	local names = {}
	for _, story in LIST do
		table.insert(names, story.name)
	end
	return names
end

-- Takes everything of the screen before away, so that several screens can follow each other in one run.
local function clear()
	Guide.to(nil)
	Talk.stop()
	Spectate.stop()
	Core.style = nil :: any
	for _, gui in game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui"):GetChildren() do
		if gui:IsA("ScreenGui") and gui.Name ~= "Backdrop" then
			gui:Destroy()
		end
	end
end

function Stories.show(name: string)
	if Core.style then
		clear()
	end
	Core.lend("MyData", MyData)
	Core.lend("Sounds", false)
	Core.lend("Comfort", false)
	UI.start(Style :: any)
	for _, story in LIST do
		if story.name == name then
			story.show()
			return
		end
	end
	error(`There is no screen "{name}" in the kit. There are: {table.concat(Stories.names(), ", ")}.`)
end

return Shared.story(Stories, Style.id == "lantern" or Style.id == "neon")

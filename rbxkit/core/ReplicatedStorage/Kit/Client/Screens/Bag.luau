--!strict
-- @part screens/bag | what the player owns: a grid that stays quick with 500 things, filters, search, the chosen thing at the side | needs ui, mydata
--
--   Bag.start{
--       title = "Your basket", key = "fish",                      -- follows MyData.get("fish")
--       items = function(saved) return list end,                   -- { { id, name, about, icon, rarity, count, tab } }
--       room = 40,                                                 -- shows 12/40
--       actions = { { text = "Sell", icon = "coin", kind = "good", press = function(item) … end } },
--   }
-- Answers: what do I have, what is it worth to me, and is there still room?
--       empty = { text = "No fish yet", note = "The perch bite at the dock.", button = { text = "Show me", press = goFishing } },
--       full = "Marta buys them at the harbour.",                -- said when nothing fits in any more
--   Bag.refresh()

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Lists = require("../Interface/Lists")
local Sizes = require("../Interface/Sizes")
local States = require("../Interface/States")
local Windows = require("../Interface/Windows")

local Bag = {}

export type Item = { id: string, name: string, about: string?, icon: string, rarity: any?, count: number?, tab: string?, a: any?, b: any?, worn: boolean? }
export type Action = { text: string, icon: string?, kind: string?, press: (Item) -> ...any, when: ((Item) -> boolean)? }
export type Plan = {
	name: string?, -- of the window, "Bag"
	title: string,
	icon: string?,
	key: string?, -- a value of MyData; its changes redraw the grid
	items: (any) -> { Item },
	tabs: { Basic.Tab }?,
	actions: { Action }?,
	room: number?,
	empty: any?, -- a sentence, or { icon, text, note, button }: what to do so that something comes in
	full: string?,
	press: string?, -- a key of the keyboard that opens it
}

local redraw: { [string]: () -> () } = {}
local choose: { [string]: (string) -> () } = {}
local WORDS = { common = "Common", uncommon = "Uncommon", rare = "Rare", epic = "Epic", legend = "Legendary" } :: { [any]: string }

function Bag.start(plan: Plan)
	local name = plan.name or "Bag"
	local saved: any = nil
	local tab = plan.tabs and plan.tabs[1].name
	local word, chosen = "", nil :: Item?
	local size = Sizes.of("bag")
	local cover: (States.Cover?) -> () = function() end
	local draw: () -> () = function() end
	local field: Frame? = nil
	local grid: ScrollingFrame?, side: Frame?, count: TextLabel? = nil, nil, nil

	local function all(): { Item }
		return plan.items(saved)
	end
	local function seen(): { Item }
		local list = {}
		for _, item in all() do
			if (not tab or tab == "all" or item.tab == tab) and (word == "" or item.name:lower():find(word, 1, true)) then
				table.insert(list, item)
			end
		end
		return list
	end

	local function showSide()
		if not side then
			return
		end
		side:ClearAllChildren()
		local item = chosen
		if not item then
			local full = #all() >= (plan.room or math.huge)
			local column = Core.box(nil, nil, { Name = "Hint", Parent = side }, { Core.list("down", 6, "center", "center") })
			if full then
				Basic.icon(plan.icon or "bag", 40).Parent = column
				Basic.text("No room for more", { size = "text", strong = true, align = "center", height = 20 }).Parent = column
			end
			Basic.text(if full and plan.full then plan.full elseif #seen() == 0 then "" else "Tap a thing to see more.", { size = "small", color = "soft", align = "center", height = 60 }).Parent = column
			return
		end
		-- a low screen has room for a picture and the buttons, or for a big picture alone
		local few = 0
		for _, action in plan.actions or {} do
			few += if not action.when or action.when(item) then 1 else 0
		end
		local room = Core.device.units.Y - 28 - 56 - 16 - few * (Core.least() + 6) -- window, its frame, the card, the buttons
		local high = if room < 158 then 50 else 72
		local bay = Core.box(nil, high, { Name = "Preview", Parent = side })
		local picture = Basic.icon(item.icon, high - 8, item.a, item.b)
		picture.AnchorPoint, picture.Position, picture.Parent = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5), bay
		local column = Core.box(nil, nil, { Name = "Info", Position = UDim2.fromOffset(0, high + 2), Size = UDim2.new(1, 0, 1, -high - 2), Parent = side }, { Core.list("down", 1, "center") })
		Basic.text(item.name, { size = "lead", strong = true, align = "center", height = 22 }).Parent = column
		if item.rarity and WORDS[item.rarity] then
			Core.box(nil, 18, { Name = "Rarity", Parent = column }, {
				Core.list("across", 5, "center", "center"),
				Core.make("Frame", { Size = UDim2.fromOffset(9, 9), BackgroundColor3 = Core.rarity(item.rarity) }, { Core.corner(0.5) }),
				Basic.text(WORDS[item.rarity], { size = "small", color = "soft" }),
			})
		end
		if item.about and room > high + 74 then
			Basic.text(item.about, { size = "small", color = "soft", align = "center", height = 30 }).Parent = column
		end
		local buttons = {}
		for i, action in plan.actions or {} do
			if not action.when or action.when(item) then
				local wish = `{name} {action.text} {item.id}`
				local waits = States.waits(wish)
				table.insert(buttons, Basic.button({ text = if waits then "One moment" else action.text, icon = if waits then nil else action.icon, kind = action.kind or (if i == 1 then "good" else "plain"), width = 0, height = 44, order = i, enabled = not waits, why = "It is on its way", press = function()
					States.wish(wish, function()
						return action.press(item)
					end, draw)
				end }))
			end
		end
		Core.make("Frame", { Name = "Actions", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, #buttons * (Core.least() + 6)), Parent = side }, { Core.list("down", 6, "center", "end"), buttons })
	end

	draw = function()
		if not grid or not States.saved(cover, draw) then
			return
		end
		local have, list = all(), seen()
		if #have == 0 then
			chosen = nil
			cover(if type(plan.empty) == "table" then plan.empty else { icon = plan.icon or "bag", text = plan.empty or "Nothing in here yet" })
		elseif #list == 0 and word ~= "" then
			cover({ icon = "search", text = `Nothing called "{word}"`, button = { text = "Show all", press = function()
				word = ""
				local box = field and field:FindFirstChild("Input")
				if box and box:IsA("TextBox") then
					box.Text = ""
				end
				draw()
			end } })
		else
			cover(nil)
		end
		Core.set(grid, list)
		if chosen then
			local still = nil
			for _, item in all() do
				if item.id == chosen.id then
					still = item
				end
			end
			chosen = still
		end
		if count then
			local full = #have >= (plan.room or math.huge)
			Core.set(count, if full then `{#have}/{plan.room}  Full` else `{#have}/{plan.room}`)
			count.TextColor3 = Core.legible(if full then "bad" else "soft", "paper", 6)
		end
		showSide()
	end
	redraw[name] = draw
	choose[name] = function(id)
		for _, item in all() do
			if item.id == id then
				chosen = item
			end
		end
		draw()
	end

	local function cell(item: Item): GuiObject
		local picture = Basic.picture(item.icon, size.picture, item.a, item.b)
		picture.AnchorPoint, picture.Position = Vector2.new(0.5, 0), UDim2.new(0.5, 0, 0, 7)
		local title = Basic.text(item.name, { name = "ItemName", size = "small", strong = true, align = "center", height = 26, least = 10 })
		title.Position, title.Size = UDim2.fromOffset(4, size.name), UDim2.new(1, -8, 0, 26)
		local number = if (item.count or 1) > 1
			then Basic.text(`x{Core.short(item.count :: number)}`, { name = "Amount", voice = "number", size = "small", align = "right", color = "light", outline = "ink", raw = true })
			else nil
		if number then
			number.AnchorPoint, number.Position, number.ZIndex = Vector2.new(1, 1), UDim2.new(1, -7, 0, size.name - 2), 4
		end
		local worn = if item.worn then Basic.icon("check", 20, "good", "good") else nil
		if worn then
			worn.Position, worn.ZIndex = UDim2.fromOffset(6, 6), 4
		end
		local card = Basic.card({ name = item.id, color = Core.rarity(item.rarity or "common"), bay = size.bay, children = { picture, title, number :: any, worn :: any }, press = function()
			chosen = item
			if grid then
				Core.set(grid, seen()) -- the mark goes with the choice
			end
			showSide()
		end })
		if chosen and chosen.id == item.id then
			local mark = Core.stroke("gold", 4, "Inner")
			mark.Name, mark.Parent = "Selected", card
		end
		return card
	end

	Windows.window({
		name = name, title = plan.title, icon = plan.icon or "bag", key = plan.press, width = size.width, height = size.height, grow = true, opened = draw,
		body = function(host)
			local body = Core.box(nil, nil, { Name = "Things", Parent = host })
			local top = 0
			if plan.tabs or #all() > 20 then
				top = Core.least() + 6
				local row = Core.box(nil, 44, { Name = "TopRow", Size = UDim2.new(1, -size.side - 10, 0, Core.least()), Parent = body }, { Core.list("across", 8) })
				if plan.tabs then
					local tabs = Basic.tabs({ list = plan.tabs, chosen = tab, width = 84, change = function(now)
						tab = now
						draw()
					end })
					tabs.Size = UDim2.fromOffset(#plan.tabs * 90 - 6, Core.least())
					tabs.Parent = row
				end
				if #all() > 20 then
					field = Basic.search({ hint = "Search", width = 130, change = function(now)
						word = now:lower()
						draw()
					end })
					field.Parent = row
				end
			end
			grid = Lists.grid({
				items = seen(), cell = Vector2.new(size.cell, size.high), gap = size.gap, draw = cell, empty = "Nothing of this kind yet.", name = "List",
				props = { Position = UDim2.fromOffset(0, top), Size = UDim2.new(1, -size.side - 10, 1, -top) },
			})
			grid.Parent = body
			local card = Basic.card({ name = "Details", width = size.side })
			card.AnchorPoint, card.Position, card.Size = Vector2.new(1, 0), UDim2.fromScale(1, 0), UDim2.new(0, size.side, 1, 0)
			card.Parent = body
			side = Core.box(nil, nil, { Position = UDim2.fromOffset(10, 8), Size = UDim2.new(1, -20, 1, -16), Parent = card })
			if plan.room then
				local label = Basic.text("", { name = "Capacity", voice = "number", size = "small", color = "soft", raw = true })
				label.AnchorPoint, label.Position, label.Parent = Vector2.new(1, 0), UDim2.new(1, -44, 0, -24), body
				count = label
			end
			cover = States.cover(host)
			showSide()
		end,
	})
	if plan.key then
		Core.follow(plan.key, function(now)
			saved = now
			if Windows.current() == name then
				draw()
			end
		end)
	end
end

function Bag.refresh(name: string?)
	local draw = redraw[name or "Bag"]
	if draw then
		draw()
	end
end

-- Shows one thing at the side, for example the one that was just found.
function Bag.choose(id: string, name: string?)
	local set = choose[name or "Bag"]
	if set then
		set(id)
	end
end

return Bag

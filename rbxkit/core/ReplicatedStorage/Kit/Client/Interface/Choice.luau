--!strict
-- @part choice | a whole window in which one chooses a thing: list, detail, main button, money, tabs, search and all its other days | needs interface-basic, interface-core, interface-lists, interface-states, interface-windows, layout
--
--	local shelter = UI.choice({
--		name = "Shelter", title = "Fern's Shelter", money = { key = "coins", icon = "coin" },
--		things = function() return { { id = "mole", name = "Mole", icon = "paw", state = { icon = "coin", text = "120", price = true } } } end,
--		detail = function(thing) return { name = thing.name, line = "Digs up a coin now and then", thing = thing, main = { text = "Adopt", press = fn } } end,
--		empty = { icon = "paw", text = "Nobody waits here today", note = "Fern finds somebody every morning." },
--	})
--	shelter.draw()          -- after a change; money, saves and wishes do it by themselves
--	shelter.choose("mole")  -- shows one of them
--
-- Shop, Bag, Offers and Quests are made with it, so an own window has their order, their states and their manners without more work.
-- Which states a thing can have, and what its button says then: Choice.offer. It is asked for each thing, so a window never says "Buy" to
-- somebody who cannot.
local Basic = require("./Basic")
local Core = require("./Core")
local Layout = require("./Layout")
local Lists = require("./Lists")
local Skins = require("./Skin")
local States = require("./States")
local Windows = require("./Windows")

export type Plan = {
	name: string, title: string, icon: string?, key: string?, -- a key of the keyboard that opens it
	things: () -> { Layout.Thing }, -- all of them; thing.tab says under which tab
	detail: (Layout.Thing) -> Layout.Detail,
	money: { key: string, icon: string, value: number? }?, -- redraws when it changes
	head: ((any) -> { GuiObject })?,
	tabs: { Basic.Tab }?,
	search: boolean?, -- without it: from 21 things on
	rows: ((Layout.Thing, any) -> ())?, -- a list of rows in place of cards: puts the content of one row into its frame
	high: any?, -- height of a row, or a function that finds it: ({ things }, width) -> number
	first: ((  { Layout.Thing }) -> string?)?, -- which one is chosen when it opens
	empty: any?, -- a cover: { icon, text, note, button }, or a function
	saved: boolean?, -- wait for the save of the player
	opened: (() -> ())?, closed: (() -> ())?, side: number?, height: number?,
}
export type Control = { draw: () -> (), choose: (string) -> (), chosen: () -> string?, say: (string?) -> () }

local Choice = {}

function Choice.window(plan: Plan): Control
	local chosen: string? = nil
	local tab, word = plan.tabs and plan.tabs[1].name, ""
	local list: ScrollingFrame?, field: Frame? = nil, nil
	local detail: ((Layout.Detail?) -> ())? = nil
	local cover: (States.Cover?) -> () = function() end
	local said: string? = nil -- the reason of the last no, until something else is chosen
	local control = {} :: Control
	local side: Frame? = nil

	local function seen(all: { Layout.Thing }): { Layout.Thing }
		local some = {}
		for _, thing in all do
			if (not tab or tab == "all" or thing.tab == tab) and (word == "" or thing.name:lower():find(word, 1, true)) then
				table.insert(some, thing)
			end
		end
		return some
	end

	local function choose(thing: Layout.Thing)
		if thing.id ~= chosen then
			chosen, said = thing.id, nil
			control.draw()
		elseif side then -- a second tap never buys, it shows where to press or why not yet
			for _, one in side:GetChildren() do
				if one:GetAttribute("Main") then
					Basic.hint(one)
				end
			end
		end
	end

	function control.draw()
		local shown, show = list, detail
		if not shown or not show or (plan.saved ~= false and not States.saved(cover, control.draw)) then
			return
		end
		local all = plan.things()
		local some = seen(all)
		if #all == 0 then
			local e = plan.empty
			cover(if type(e) == "function" then e() elseif type(e) == "table" then e else { icon = plan.icon, text = e or "Nothing here yet" })
		elseif #some == 0 and word ~= "" then
			cover({ icon = "search", text = `Nothing called "{word}"`, button = { text = "Show all", press = function()
				local box = field and field:FindFirstChild("Input")
				word = ""
				if box and box:IsA("TextBox") then
					box.Text = ""
				end
				control.draw()
			end } })
		else
			cover(nil)
		end
		local now: Layout.Thing? = nil
		for _, thing in some do
			if thing.id == chosen then
				now = thing
			end
		end
		if not now and #some > 0 then -- the first one that is worth a look, never an empty side
			local first = plan.first and plan.first(some)
			for _, thing in some do
				if thing.id == first or (not first and not now and not thing.locked) then
					now = thing
				end
			end
			now = now or some[1]
			chosen = (now :: Layout.Thing).id
		end
		Core.set(shown, { items = some, chosen = chosen })
		if now then
			local d = plan.detail(now)
			if said then
				d.says = said
			end
			show(d)
		else
			show(nil)
		end
	end
	function control.choose(id: string)
		chosen, said = id, nil
		control.draw()
	end
	function control.chosen(): string?
		return chosen
	end
	-- Shows a reason in the place of the picture, for example a no of the server.
	function control.say(why: string?)
		said = why
		control.draw()
	end

	Windows.window({
		name = plan.name, title = plan.title, icon = plan.icon, key = plan.key, height = plan.height, grow = true, money = plan.money, head = plan.head, closed = plan.closed,
		opened = function()
			said = nil
			if plan.opened then
				plan.opened()
			end
			control.draw()
		end,
		body = function(host)
			local body = Core.box(nil, nil, { Name = "Things", Parent = host })
			local left, right = Layout.split(body, plan.side)
			local top = 0
			local searches = plan.search or (plan.search == nil and #plan.things() > 20)
			if plan.tabs or searches then
				top = Core.least() + Core.GAP
				local row = Core.box(nil, Core.least(), { Name = "TopRow", Parent = left }, { Core.list("across", Core.GAP) })
				if plan.tabs then
					local wide = math.min(116, 88 + (if #plan.tabs <= 3 then 12 else 0))
					local tabs = Basic.tabs({ list = plan.tabs, chosen = tab, width = wide, change = function(now)
						tab = now
						control.draw()
					end })
					tabs.Size = UDim2.fromOffset(#plan.tabs * (wide + Core.GAP) - Core.GAP, Core.least())
					tabs.Parent = row
				end
				if searches then
					local new = Basic.search({ hint = "Search", width = 130, change = function(now)
						word = now:lower()
						control.draw()
					end })
					Core.make("UIFlexItem", { FlexMode = Enum.UIFlexMode.Fill, Parent = new }) -- it takes what the tabs leave free
					new.Parent, field = row, new
				end
			end
			local props = { Position = UDim2.fromOffset(0, top), Size = UDim2.new(1, 0, 1, -top) }
			local rows = plan.rows
			if rows then
				local items: { Layout.Thing } = {}
				local new
				local grounds: { [string]: GuiObject } = {}
				local gap = 6
				new = Lists.grid({
					items = {}, gap = gap, name = "List", props = props, plan = function(count, width, height)
						local least = if type(plan.high) == "function" then plan.high(items, width) else plan.high or 60
						return { columns = 1, height = Layout.rows(count, least, height, gap, nil, 0.6) }
					end, draw = function(thing: Layout.Thing)
						local under = Core.box(nil, nil, { Name = "Ground" })
						local look = Skins.now().place(under, { chosen = thing.id == chosen, locked = thing.locked }) or {}
						grounds[thing.id] = under
						local base = Core.make("TextButton", { Name = thing.id, BackgroundTransparency = 1 })
						rows(thing, { frame = base, look = look })
						Basic.pressable(base, { down = function() end, over = function() end }, { press = function() choose(thing) end })
						return base
					end, under = function(thing: Layout.Thing) return grounds[thing.id] end,
				})
				Core.settable(new, function(now: any)
					items = now.items
					Lists.fill(new, items)
				end)
				list = new
			else
				list = Layout.things({ items = {}, choose = choose, name = "List", props = props, empty = "Nothing of this kind today." })
			end
			(list :: ScrollingFrame).Parent = left
			detail, side = Layout.detail(right), right
			cover = States.cover(host)
		end,
	})
	if plan.money then
		Core.follow(plan.money.key, function()
			if Windows.current() == plan.name then
				control.draw()
			end
		end)
	end
	return control
end

export type Case = {
	price: number?, icon: string?, -- what it costs, and the sign of the money
	have: number?, unit: string?, -- what the player has; "coins", said behind what is missing
	yours: boolean?, -- he owns it
	locked: string?, -- the condition in two or three words: "Level 8", "Win ten nights". It stands on the card, on the button, and in "Comes with Level 8"
	waits: boolean?, -- his wish is on its way
	verb: string?, -- on the button: "Buy" when missing
	press: () -> (),
}

-- What a thing says in the list and on its button: the same five cases in every window.
--   yours: tick, "Yours"   locked: lock, "Level 8"   too expensive: the price and "316 more"   waits: "One moment"   else: the price and the verb
local KNOWN = { price = true, icon = true, have = true, unit = true, yours = true, locked = true, waits = true, verb = true, press = true }
function Choice.offer(case: Case): (Layout.State, string?, Layout.Main)
	for key in case :: any do
		if not KNOWN[key] then -- a misspelled word would sell somebody what he owns
			error(`UI.offer does not know "{key}". It knows price, icon, have, unit, yours, locked, waits, verb and press.`, 2)
		end
	end
	local price, unit = case.price or 0, case.unit or "coins"
	local cost: Layout.State = { icon = case.icon, text = if price > 0 then Core.short(price) else "Free", price = true }
	local missing = price - (case.have or math.huge)
	if case.yours then
		return { icon = "check", text = "Yours" }, nil, { text = "Yours", icon = "check", enabled = false, why = "You own it already", name = "Buy" }
	elseif case.locked then
		return { icon = "lock" }, case.locked, { text = if #case.locked <= 14 then case.locked else "Locked", icon = "lock", enabled = false, why = `Comes with {case.locked}`, name = "Buy" }
	elseif case.waits then
		return cost, nil, { text = "One moment", enabled = false, why = "It is on its way", name = "Buy" }
	elseif missing > 0 then
		return cost, `{Core.short(missing)} more`, { text = `{Core.short(missing)} more {unit}`, enabled = false, why = `{Core.short(missing)} more to go`, name = "Buy" }
	end
	return cost, nil, { text = case.verb or "Buy", price = { icon = case.icon, text = if price > 0 then Core.short(price) else "Free" }, press = case.press, name = "Buy", sound = "" }
end

return Choice

--!strict
-- @part screens/bag | what the player owns: a grid that stays quick with 500 things, tabs, search, the chosen thing at the side | needs ui, choice, mydata
--
--   Bag.start{
--       title = "Your basket", key = "fish",                      -- follows MyData.get("fish")
--       items = function(saved) return list end,                   -- { { id, name, about, icon, rarity, count, tab, worn, new } }
--       room = 40,                                                 -- shows 12 of 40
--       actions = { { text = "Sell", icon = "coin", kind = "good", press = function(item) … end } },
--   }
-- Answers: what do I have, what is it worth to me, and is there still room?
--       empty = { text = "No fish yet", note = "The perch bite at the dock.", button = { text = "Show me", press = goFishing } },
--       full = "Marta buys them at the harbour.",                -- said when nothing fits in any more
-- The first action that fits is the main button, the others stand above it. An action may cost or bring something: price = { icon = "coin", text = "40" }.
--   Bag.refresh()

local Basic = require("../Interface/Basic")
local Choice = require("../Interface/Choice")
local Core = require("../Interface/Core")
local Layout = require("../Interface/Layout")
local Sizes = require("../Interface/Sizes")
local States = require("../Interface/States")

local Bag = {}

export type Item = {
	id: string, name: string, about: string?, icon: string?, picture: string?, model: any?, rarity: any?, count: number?, tab: string?, a: any?, b: any?, worn: boolean?, new: boolean?,
	locked: string?, -- how to earn it: "Win a night with fog"
}
export type Action = { text: string, icon: string?, kind: string?, press: (Item) -> ...any, when: ((Item) -> boolean)?, price: { icon: string?, text: string }? }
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

local open: { [string]: Choice.Control } = {}

function Bag.start(plan: Plan)
	local name = plan.name or "Bag"
	local saved: any = nil
	local count: TextLabel? = nil
	local control: Choice.Control

	local function full(many: number): boolean
		return plan.room ~= nil and many >= plan.room
	end

	control = Choice.window({
		name = name, title = plan.title, icon = plan.icon or "bag", key = plan.press, tabs = plan.tabs, side = if Sizes.of("bag").side > 0 then Sizes.of("bag").side else nil,
		head = if plan.room
			then function(ground)
				local label = Basic.text("", { name = "Capacity", size = "text", strong = true, color = ground.text, raw = true })
				count = label
				return { label }
			end
			else nil,
		things = function()
			local list, items = {}, plan.items(saved)
			for _, item in items do
				local thing = table.clone(item) :: any
				local word = Layout.rarity(item.rarity)
				thing.state = if item.locked then { icon = "lock" } elseif item.worn then { icon = "check", text = "Worn" } elseif word then { text = word, rarity = true } else nil
				thing.note, thing.locked, thing.way = item.locked, item.locked ~= nil, item.locked
				table.insert(list, thing)
			end
			if count then
				Core.set(count, if full(#items) then `Full: {#items} of {plan.room}` else `{#items} of {plan.room}`)
			end
			return list
		end,
		detail = function(thing)
			local item = thing :: any
			local d: Layout.Detail = { name = item.name, line = item.about, rarity = item.rarity, thing = thing, more = {} }
			if item.way then
				d.line, d.main = `{item.way}.`, { text = "Locked", icon = "lock", enabled = false, why = item.way }
				return d
			end
			if full(#plan.items(saved)) and plan.full then
				d.line = plan.full -- the way out of a full bag is worth more than what the thing is good for
			end
			for _, action in plan.actions or {} do
				if not action.when or action.when(item) then
					local wish = `{name} {action.text} {item.id}`
					local waits = States.waits(wish)
					local button: Layout.Main = {
						name = action.text, text = if waits then "One moment" else action.text, icon = if waits then nil else action.icon, price = action.price, kind = action.kind, enabled = not waits, why = "It is on its way",
						press = function()
							States.wish(wish, function()
								return action.press(item)
							end, control.draw)
						end,
					}
					if d.main then
						button.kind = if action.kind == "good" then "plain" else action.kind
						table.insert(d.more :: any, button)
					else
						d.main = button
					end
				end
			end
			if not d.main and item.worn then
				d.main = { text = "Worn", icon = "check", enabled = false, why = "You wear it already" }
			end
			return d
		end,
		empty = function()
			local e = plan.empty
			return if type(e) == "table" then e else { icon = plan.icon or "bag", text = e or "Nothing in here yet" }
		end,
	})
	open[name] = control
	if plan.key then
		Core.follow(plan.key, function(now)
			saved = now
			control.draw()
		end)
	end
end

function Bag.refresh(name: string?)
	local control = open[name or "Bag"]
	if control then
		control.draw()
	end
end

-- Shows one thing at the side, for example the one that was just found.
function Bag.choose(id: string, name: string?)
	local control = open[name or "Bag"]
	if control then
		control.choose(id)
	end
end

return Bag

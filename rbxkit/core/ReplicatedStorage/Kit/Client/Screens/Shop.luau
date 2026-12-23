--!strict
-- @part screens/shop | a shop window for coins of the game: cards with picture, one line, price; one big thing first | needs ui, mydata
--
--   Shop.start{
--       title = "Fish Stall", money = { key = "coins", icon = "coin" },
--       goods = { { id = "rod2", name = "Willow Rod", about = "Reaches the deep water", price = 120, icon = "rod", rarity = "rare" } },
--       owned = function(id) return MyData.get("rods")[id] == true end,
--       buy = function(id) return Messages.buy:askAsync(id) end,      -- true, or false and why; send() without an answer works too
--       empty = { text = "Sold out", note = "The next boat comes at noon." },
--   }
-- Answers: what can I buy next, and what does it do for me?
--   Shop.refresh()                 after a purchase, when owned() changed; money refreshes it by itself
--
-- The server owns the prices and decides. This window only shows what the shared table says and sends the name of the thing.
-- For things that cost Robux use Offers.

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Lists = require("../Interface/Lists")
local Sizes = require("../Interface/Sizes")
local States = require("../Interface/States")
local Windows = require("../Interface/Windows")

local Shop = {}

export type Good = {
	id: string,
	name: string,
	about: string?, -- one short line: what it does for me
	price: number,
	icon: string,
	rarity: any?,
	tab: string?,
	locked: string?, -- why it cannot be bought yet: "Level 5"
	a: any?, -- colours of the picture
	b: any?,
}
export type Plan = {
	name: string?, -- of the window, "Shop"
	title: string,
	icon: string?,
	goods: { Good },
	money: { key: string, icon: string, value: number? },
	tabs: { Basic.Tab }?, -- goods with tab = "rods" stand under the tab "rods"
	owned: ((string) -> boolean)?,
	buy: (string) -> ...any,
	empty: States.Cover?,
	key: string?,
}

local refresh: { [string]: () -> () } = {}

function Shop.start(plan: Plan)
	local name = plan.name or "Shop"
	local have = plan.money.value or 0
	local chosen = plan.tabs and plan.tabs[1].name
	local grid: ScrollingFrame? = nil
	local cover: (States.Cover?) -> () = function() end
	local size = Sizes.of("shop")
	local draw: () -> () = function() end

	local function seen(): { Good }
		local list = {}
		for _, good in plan.goods do
			if not chosen or good.tab == chosen then
				table.insert(list, good)
			end
		end
		return list
	end

	local function card(good: Good): GuiObject
		local owned = plan.owned ~= nil and plan.owned(good.id)
		local short, wish = good.price - have, `{name} {good.id}`
		local waits = States.waits(wish)
		local buy
		if owned then
			buy = Basic.text("Yours", { name = "Owned", size = "text", strong = true, color = "soft", align = "center", height = Core.least() })
		else
			buy = Basic.button({
				text = if waits then "One moment" elseif good.locked then good.locked else Core.short(good.price), icon = if waits then nil elseif good.locked then "lock" else plan.money.icon, width = 0, height = 44,
				kind = "good", name = "Buy", enabled = not waits and not good.locked and short <= 0, sound = "",
				why = if waits then "It is on its way" elseif good.locked then `Comes with {good.locked}` else `{Core.short(short)} more to go`,
				press = function()
					Core.sound("buy")
					States.wish(wish, function()
						return plan.buy(good.id)
					end, draw)
				end,
			})
		end
		buy.AnchorPoint, buy.Position, buy.Name = Vector2.new(0.5, 1), UDim2.new(0.5, 0, 1, -7), "Buy"
		buy.Size = UDim2.new(1, -14, 0, Core.least())
		local picture = Basic.picture(good.icon, size.picture, good.a, good.b, good.locked ~= nil)
		picture.AnchorPoint, picture.Position = Vector2.new(0.5, 0), UDim2.new(0.5, 0, 0, 3)
		local two = (utf8.len(good.name) or 0) > size.letters -- a long name takes a second line from the sentence below
		local high = if two then 32 else 19
		local title = Basic.text(good.name, { name = "ItemName", voice = "text", strong = true, size = "text", align = "center", height = high })
		title.Position, title.Size = UDim2.fromOffset(6, size.name), UDim2.new(1, -12, 0, high)
		local sentence = good.about or ""
		if two and #sentence > 24 then
			sentence = "" -- a long name and a long sentence: the card would be full of letters
		end
		local about = Basic.text(sentence, { name = "Description", size = "small", color = "soft", align = "center", height = if two then 14 else 29 })
		about.Position, about.Size = UDim2.fromOffset(6, if two then size.about + 13 else size.about), UDim2.new(1, -12, 0, if two then 14 else 29)
		local whole = Basic.card({ name = good.id, color = if good.rarity then Core.rarity(good.rarity) else nil, bay = size.bay, children = { picture, title, about, buy } })
		if #(good.about or "") > (if two then 24 else 48) then
			Basic.tip(whole, `{good.name}: {good.about}`) -- the full sentence for whoever holds the card
		end
		return whole
	end

	draw = function()
		if not grid or not States.saved(cover, function() draw() end) then
			return
		end
		cover(if #plan.goods == 0 then plan.empty or { icon = "shop", text = "Nothing for sale here today", note = "Look in again tomorrow." } else nil)
		Core.set(grid, seen())
	end
	refresh[name] = draw

	Windows.window({
		name = name, title = plan.title, icon = plan.icon or "shop", key = plan.key, width = size.width, height = size.height, grow = true,
		opened = draw,
		body = function(body)
			local purse = Basic.counter({ icon = plan.money.icon, key = plan.money.key, value = have, name = "Money", size = 34 })
			purse.AnchorPoint, purse.Position = Vector2.new(1, 0), UDim2.new(1, -44, 0, -36)
			purse.Parent = body
			local left = 0
			if plan.tabs then
				left = size.tabs + 10
				Basic.tabs({ list = plan.tabs, chosen = chosen, how = "down", width = size.tabs, change = function(tab)
					chosen = tab
					draw()
				end }).Parent = body
			end
			grid = Lists.grid({
				items = seen(), cell = Vector2.new(size.cell, size.high + Core.least()), draw = card, empty = "Nothing of this kind today.", name = "List",
				props = { Position = UDim2.fromOffset(left, 0), Size = UDim2.new(1, -left, 1, 0) },
			})
			grid.Parent = body
			cover = States.cover(body)
		end,
	})
	Core.follow(plan.money.key, function(now)
		have = now or 0
		if Windows.current() == name then
			draw()
		end
	end)
end

function Shop.refresh(name: string?)
	local draw = refresh[name or "Shop"]
	if draw then
		draw()
	end
end

return Shop

--!strict
-- @part screens/shop | a shop window for coins of the game: the goods at the left, the chosen one with its price at the right | needs ui, choice, mydata
--
--   Shop.start{
--       title = "Fish Stall", money = { key = "coins", icon = "coin", name = "coins" },
--       goods = { { id = "rod2", name = "Willow Rod", about = "Reaches the deep water", price = 120, icon = "rod" } },
--       owned = function(id) return MyData.get("rods")[id] == true end,
--       buy = function(id) return Messages.buy:askAsync(id) end,      -- true, or false and why; send() without an answer works too
--       keeper = { name = "Marta", who = marta },                      -- he answers with his face when the server says no
--       empty = { text = "Sold out", note = "The next boat comes at noon." },
--   }
-- Answers: what can I buy next, and what does it do for me?
--   Shop.refresh()                 after a purchase, when owned() changed; money refreshes it by itself
-- A good may have facts = { { "Reach", "22", "26", "b" } } (what, now, then, which is better) and heads = { nowThing, thenThing }: then the
-- right side compares; without them it shows the thing large.
--
-- The server owns the prices and decides. This window only shows what the shared table says and sends the name of the thing.
-- For things that cost Robux use Offers.

local Basic = require("../Interface/Basic")
local Choice = require("../Interface/Choice")
local Core = require("../Interface/Core")
local Layout = require("../Interface/Layout")
local Sizes = require("../Interface/Sizes")
local States = require("../Interface/States")

local Shop = {}

export type Good = {
	id: string,
	name: string,
	about: string?, -- one short line: what it does for me
	price: number,
	icon: string?, -- or picture, or model: the thing itself
	picture: string?,
	model: any?,
	rarity: any?,
	tab: string?,
	locked: string?, -- how to get it: "Level 5", "Lamp 3"
	new: boolean?,
	facts: { { any } }?,
	heads: { any }?,
	a: any?, -- colours of the drawn sign
	b: any?,
}
export type Plan = {
	name: string?, -- of the window, "Shop"
	title: string,
	icon: string?,
	goods: { Good },
	money: { key: string, icon: string, value: number?, name: string? },
	tabs: { Basic.Tab }?, -- goods with tab = "rods" stand under the tab "rods"
	owned: ((string) -> boolean)?,
	buy: (string) -> ...any,
	verb: string?, -- on the button: "Buy" when missing
	keeper: any?,
	empty: States.Cover?,
	key: string?,
}

local open: { [string]: Choice.Control } = {}

function Shop.start(plan: Plan)
	local name, money = plan.name or "Shop", plan.money
	local have = money.value or 0
	local control: Choice.Control

	local function case(good: Good): (Layout.State, string?, Layout.Main)
		return Choice.offer({
			price = good.price, icon = money.icon, have = have, unit = money.name or money.key, verb = plan.verb, yours = plan.owned ~= nil and plan.owned(good.id), locked = good.locked, waits = States.waits(`{name} {good.id}`),
			press = function()
				Core.sound("buy")
				States.wish(`{name} {good.id}`, function()
					return plan.buy(good.id)
				end, control.draw, function(ok, why)
					if not ok and why and plan.keeper then
						control.say(why)
						return true
					end
					return nil
				end)
			end,
		})
	end

	control = Choice.window({
		name = name, title = plan.title, icon = plan.icon or "shop", key = plan.key, money = money, tabs = plan.tabs, side = if Sizes.of("shop").side > 0 then Sizes.of("shop").side else nil,
		things = function()
			local list = {}
			for _, good in plan.goods do
				local thing = table.clone(good) :: any
				thing.state, thing.note = case(good)
				thing.locked, thing.why, thing.rarity, thing.rare = good.locked ~= nil, good.locked, nil, good.rarity
				table.insert(list, thing)
			end
			return list
		end,
		first = function(things)
			for _, thing in things do -- the first one he can pay for and does not have
				local owned = plan.owned ~= nil and plan.owned(thing.id)
				if not owned and not thing.locked and (thing :: any).price <= have then
					return thing.id
				end
			end
			return nil
		end,
		detail = function(thing)
			local good = thing :: any
			local _, _, main = case(table.freeze({ id = good.id, name = good.name, price = good.price, locked = good.why }) :: any)
			return {
				name = good.name, line = if good.why then `Comes with {good.why}.` else good.about, rarity = good.rare, thing = thing, rows = good.facts, heads = good.heads, main = main, who = plan.keeper,
			}
		end,
		empty = plan.empty or { icon = "shop", text = "Nothing for sale here today", note = "Look in again tomorrow." },
	})
	open[name] = control
	Core.follow(money.key, function(now)
		have = now or 0
	end)
end

function Shop.refresh(name: string?)
	local control = open[name or "Shop"]
	if control then
		control.draw()
	end
end

-- Shows one good, for example the one a character has just talked about.
function Shop.choose(id: string, name: string?)
	local control = open[name or "Shop"]
	if control then
		control.choose(id)
	end
end

return Shop

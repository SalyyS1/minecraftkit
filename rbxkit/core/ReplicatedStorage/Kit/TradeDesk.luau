--!strict
-- @part tradedesk | connects the trade window of the player with the server: invitations, what I give, both yes | needs mydata, ui
-- Runs on the device. The messages are the ones in the head of ServerScriptService/Kit/Trade.
--
--	TradeDesk.start({ messages = Messages, items = ITEMS, money = "coins" })     -- ITEMS: Shared/Content/Items: name, icon, rarity
--	TradeDesk.invite(player)                                                      -- from a prompt at his figure or a list of players
--	TradeDesk.give("apple")    TradeDesk.take("apple")    TradeDesk.ready(true)     -- what the window does when something is pressed
--
-- It only shows what the server says and sends wishes. One press gives one piece of a stack, or 10 of the money.
local Trade = require("@game/ReplicatedStorage/Kit/Client/Screens/Trade") :: any
local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")
local UI = require("@game/ReplicatedStorage/Kit/Client/UI") :: any

export type Plan = { messages: any, items: any, money: string?, moneyIcon: string?, moneyStep: number? }
type Offer = { things: { [string]: number }, money: number }

local TradeDesk = {}
local plan: Plan
local mine: Offer = { things = {}, money = 0 }
local state: any = nil

local function item(key: string, kind: string, amount: number): any
	local about = plan.items[kind] or {}
	return { id = key, name = about.name or kind, icon = about.icon or "bag", rarity = about.rarity, count = amount }
end

local function money(amount: number): any
	return { id = "money", name = plan.money, icon = plan.moneyIcon or "coin", count = amount }
end

local function shown(side: any): { any }
	local list = {}
	for _, one in side.things do
		table.insert(list, item(one.key, one.kind, one.amount))
	end
	if side.money > 0 then
		table.insert(list, money(side.money))
	end
	return list
end

-- What is left of my bag beside the offer.
local function left(): { any }
	local list = {}
	for key, thing in MyData.get("items") or {} do
		local kind = if type(thing) == "table" then thing.kind else key
		local rest = (if type(thing) == "number" then thing else 1) - (mine.things[key] or 0)
		if rest > 0 and plan.items[kind] and plan.items[kind].trade ~= false then
			table.insert(list, item(key, kind, rest))
		end
	end
	local purse = if plan.money then (MyData.get(plan.money) or 0) - mine.money else 0
	if purse > 0 then
		table.insert(list, 1, money(purse))
	end
	return list
end

local function send()
	local keys, amounts = {}, {}
	for key, amount in mine.things do
		table.insert(keys, key)
		table.insert(amounts, amount)
	end
	plan.messages.tradeOffer:send(keys, amounts, mine.money)
end

local function change(id: string, more: number)
	if id == "money" then
		local step = plan.moneyStep or 10
		mine.money = math.clamp(mine.money + more * step, 0, MyData.get(plan.money :: string) or 0)
	else
		local amount = (mine.things[id] or 0) + more
		mine.things[id] = if amount > 0 then amount else nil
	end
	send()
end

local function hear(new: any)
	if new.invitedBy then
		UI.ask({
			title = "Trade", text = `{new.invitedBy.DisplayName} wants to trade with you.`, yes = "Look at it", no = "Not now", icon = "swap",
			done = function(yes: boolean)
				if yes then
					TradeDesk.invite(new.invitedBy)
				end
			end,
		})
	elseif new.note then
		UI.toast(new.note, "info")
	elseif new.over then
		state = nil
		Trade.hide(new.over, new.done)
	else
		if not state then
			mine = { things = {}, money = 0 }
		end
		state = new
		Trade.show({
			partner = new.with.DisplayName, mine = shown(new.mine), theirs = shown(new.theirs), have = left(),
			iReady = new.myYes, theyReady = new.theirYes, ends = new.closesAt,
		})
	end
end

function TradeDesk.invite(player: Player)
	plan.messages.tradeInvite:send(player)
end

function TradeDesk.give(id: string)
	change(id, 1)
end

function TradeDesk.take(id: string)
	change(id, -1)
end

function TradeDesk.ready(yes: boolean)
	if state then
		plan.messages.tradeAccept:send(state.version, yes) -- the version he looks at, never "the newest"
	end
end

function TradeDesk.start(given: Plan)
	plan = given
	Trade.start({
		give = TradeDesk.give,
		take = TradeDesk.take,
		ready = TradeDesk.ready,
		leave = function()
			plan.messages.tradeCancel:send()
		end,
	})
	plan.messages.tradeState:listen(hear)
end

return TradeDesk

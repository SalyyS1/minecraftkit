--!strict
-- @part trade | players swap things and money in a window with both offers; nothing gets doubled or lost | needs envelopes, inventory, offers, playerdata, policy
-- Copy these lines into Shared/Messages.luau:
--
--	tradeInvite = { from = "client", rate = 0.5, args = { Net.object("Player") } },
--	tradeOffer = { from = "client", rate = 5, args = { Net.list(Net.id(40), 20), Net.list(Net.whole(1, 1_000_000), 20), Net.whole(0, 1e12) } },
--	tradeAccept = { from = "client", rate = 3, args = { Net.whole(1, 1e9), Net.flag() } },     -- the version on the screen, yes or no
--	tradeCancel = { from = "client", rate = 3 },
--	tradeState = { from = "server", args = { Net.any() } },                         -- what the window shows
--
--	Trade.start({ messages = Messages, money = "coins", paid = true })              -- paid: some things can be bought with Robux
--	on the device: TradeDesk.start({ messages = Messages, items = ITEMS, money = "coins" })
--
-- Way of a trade: A invites B, B invites A (that is his "yes"). Each change clears both "I agree" and blocks the button for
-- 3 seconds. When both agreed there are 5 seconds to stop. Then the server looks again and swaps through Envelopes.
-- A gift is a trade with one empty side and needs the same care. Both players must stay on this server until the end.
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local Offers = require("@game/ReplicatedStorage/Kit/Offers")
local Envelopes = require("./Envelopes")
local Inventory = require("./Inventory")
local PlayerData = require("./PlayerData")
local Policy = require("./Policy")

export type Settings = {
	messages: { [string]: any },
	money: string?, -- a field of the save, or nothing
	most: number?, -- the most money a wallet holds
	paid: boolean?, -- false only when nothing in the game can be bought with Robux, directly or through game money
	allowed: ((player: Player) -> boolean)?, -- for example: played for an hour, or not in a country where trade is a problem
}
type Table = { players: { Player }, talk: Offers.Talk, busy: boolean, id: string }

local INVITE = 20 -- seconds an invitation stays open
local REST = 10 -- seconds between two trades of a player

local Trade = {}
local settings: Settings
local tables: { [Player]: Table } = {}
local invites: { [Player]: { to: Player, at: number } } = {}
local rested: { [Player]: number } = {}

local function tell(player: Player, state: any)
	settings.messages.tradeState:send(player, state)
end

-- What the screen needs to draw an offer: names alone would hide which sword it is.
local function picture(owner: Player, offer: Offers.Offer): any
	local data, things = PlayerData.get(owner), {}
	for key, amount in offer.things do
		local thing = data and data.items[key]
		table.insert(things, { key = key, amount = amount, kind = if type(thing) == "table" then thing.kind else key, thing = if type(thing) == "table" then thing else nil })
	end
	return { things = things, money = if settings.money then offer.money[settings.money] or 0 else 0 }
end

local function show(one: Table)
	local shared = workspace:GetServerTimeNow() - os.clock() -- the devices know only this clock
	for side, player in one.players do
		local other = 3 - side
		tell(player, {
			with = one.players[other],
			version = one.talk.version,
			mine = picture(player, one.talk.offers[side]),
			theirs = picture(one.players[other], one.talk.offers[other]),
			myYes = one.talk.agreed[side],
			theirYes = one.talk.agreed[other],
			openAt = one.talk.openAt + shared,
			closesAt = if one.talk.closesAt then one.talk.closesAt + shared else nil,
			swapping = one.busy,
		})
	end
end

local function finish(one: Table, why: string, done: boolean)
	for _, player in one.players do
		if tables[player] == one then
			tables[player] = nil
			rested[player] = os.clock()
			if player.Parent == Players then
				tell(player, { over = why, done = done })
			end
		end
	end
end

-- May this player trade at all right now? A sentence when not.
local function hindrance(player: Player): string?
	local data = PlayerData.get(player)
	if not data then
		return "One moment please."
	elseif settings.paid ~= false and not Policy.may(player, "trade") then
		return "Trading is not available."
	elseif settings.allowed and not settings.allowed(player) then
		return "Trading is not available yet."
	elseif data.trade then
		return "Your last trade is still on its way."
	elseif tables[player] or os.clock() - (rested[player] or -math.huge) < REST then
		return "Please wait a moment."
	end
	return nil
end

-- Does he own what he offers, may it be traded, and does the other have room? Asked at every change and again at the end.
local function problem(giver: Player, offer: Offers.Offer): string?
	local data = PlayerData.get(giver)
	if not data then
		return "One moment please."
	end
	for key, amount in offer.things do
		local thing = data.items[key]
		local kind = Inventory.kind(key, thing)
		local have = if type(thing) == "number" then thing elseif thing then 1 else 0
		if have < amount then
			return "This is not in your bag."
		elseif not kind or kind.trade == false then
			return "This cannot be traded."
		end
	end
	for field, amount in offer.money do
		if data[field] < amount then
			return `You do not have so many {field}.`
		end
	end
	return nil
end

local function noRoom(taker: Player, gives: Offers.Offer, takes: Offers.Offer): boolean
	local data = PlayerData.get(taker)
	if not data then
		return true
	end
	local items = table.clone(data.items)
	for key, amount in gives.things do
		items[key] = if type(items[key]) == "number" and items[key] > amount then items[key] - amount else nil
	end
	for key, amount in takes.things do
		items[key] = if type(items[key]) == "number" then items[key] + amount else amount
	end
	local field = settings.money
	local full = field ~= nil and data[field] - (gives.money[field] or 0) + (takes.money[field] or 0) > (settings.most or math.huge)
	return full or Inventory.used({ items = items }) > Inventory.places()
end

local function closeAsync(one: Table)
	local a, b, talk = one.players[1], one.players[2], one.talk
	one.busy = true
	show(one)
	for side, player in one.players do
		local wrong = problem(player, talk.offers[side])
		if wrong then
			return finish(one, "Something in the offer is gone.", false)
		elseif noRoom(player, talk.offers[side], talk.offers[3 - side]) then
			return finish(one, `{player.DisplayName} has no room for that.`, false)
		end
	end
	local answer = Envelopes.swapAsync(a, b, talk.offers[1], talk.offers[2])
	if answer == "done" then
		for side, player in one.players do
			PlayerData.update(player, function(data)
				data._trades = data._trades or {}
				table.insert(data._trades, { id = one.id, at = os.time(), with = one.players[3 - side].UserId, gave = talk.offers[side], got = talk.offers[3 - side] })
				if #data._trades > 20 then
					table.remove(data._trades, 1)
				end
			end)
		end
	end
	local words = { done = "Done!", void = "The trade did not work. Everybody keeps his things.", later = "The trade is on its way. It will be finished soon." }
	finish(one, words[answer], answer == "done")
end

local function invite(player: Player, other: Player)
	local wrong = if other == player then "Choose another player." else hindrance(player)
	if wrong or hindrance(other) then
		return tell(player, { note = wrong or `{other.DisplayName} cannot trade right now.` })
	end
	local mine, back = invites[player], invites[other]
	if mine and mine.to == other and os.clock() - mine.at < INVITE then
		return -- asked already; nobody should be asked ten times
	elseif not (back and back.to == player and os.clock() - back.at < INVITE) then
		invites[player] = { to = other, at = os.clock() }
		return tell(other, { invitedBy = player, seconds = INVITE })
	end
	invites[player], invites[other] = nil, nil
	local one: Table = { players = { other, player }, talk = Offers.new(os.clock()), busy = false, id = HttpService:GenerateGUID(false) }
	tables[player], tables[other] = one, one
	show(one)
end

local function change(player: Player, keys: { string }, amounts: { number }, money: number)
	local one = tables[player]
	if not one or one.busy or #keys ~= #amounts then
		return
	end
	local offer: Offers.Offer = { things = {}, money = {} }
	for index, key in keys do
		if offer.things[key] then
			return -- the same thing twice
		end
		offer.things[key] = amounts[index]
	end
	if settings.money and money > 0 then
		offer.money[settings.money] = money
	end
	local side = if one.players[1] == player then 1 else 2
	local wrong = problem(player, offer)
	if not wrong then
		wrong = select(2, Offers.change(one.talk, side, offer, os.clock()))
	end
	if wrong then
		return tell(player, { note = wrong })
	end
	show(one)
end

function Trade.start(given: Settings)
	settings = given
	local messages = given.messages
	Envelopes.start()
	messages.tradeInvite:listen(invite)
	messages.tradeOffer:listen(change)
	messages.tradeAccept:listen(function(player, version, yes)
		local one = tables[player]
		if one and not one.busy then
			local side = if one.players[1] == player then 1 else 2
			if yes then
				local ok, say = Offers.accept(one.talk, side, version, os.clock())
				if not ok then
					tell(player, { note = say })
				end
			else
				Offers.think(one.talk, side) -- also stops the countdown
			end
			show(one)
		end
	end)
	messages.tradeCancel:listen(function(player)
		local one = tables[player]
		invites[player] = nil
		if one and not one.busy then
			finish(one, `{player.DisplayName} closed the trade.`, false)
		end
	end)
	Players.PlayerRemoving:Connect(function(player)
		local one = tables[player]
		invites[player], rested[player] = nil, nil
		if one and not one.busy then
			finish(one, `{player.DisplayName} left.`, false)
		end
		tables[player] = nil
	end)
	task.spawn(function()
		while true do
			task.wait(0.2)
			local seen: { [Table]: boolean } = {}
			for _, one in table.clone(tables) do
				if not seen[one] and not one.busy then
					seen[one] = true
					if Offers.closed(one.talk, os.clock()) then
						task.spawn(closeAsync, one)
					elseif Offers.asleep(one.talk, os.clock()) then
						finish(one, "The trade was closed because nothing happened.", false)
					end
				end
			end
		end
	end)
end

return Trade

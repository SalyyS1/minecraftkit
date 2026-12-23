--!strict
-- @part shop | sells and buys back for money of the game: price from the list, everything or nothing, a reason for every no | needs inventory, playerdata, touch, values, wallet
--
--	Shop.start({                                                       -- Shared/Content/Shop.luau; the screen reads the same list
--		apple = { price = { coins = 3 }, sell = { coins = 1 } },       -- gives the thing "apple" of the Inventory
--		boots = { price = { coins = 25 }, once = true },
--		speed = { price = { coins = 50 }, give = function(data, amount) data.speed += amount end, most = 1 },
--		sword = { price = { coins = 200 }, at = "smith" },             -- only near a part with the tag Shop and Id = "smith"
--	})
--	Messages.buy:listen(function(player, id, amount)                  -- the message carries an id and a number, never a price
--		local ok, say = Shop.buy(player, id, amount)
--		Messages.notice:send(player, say)
--	end)
--	Shop.sell(player, key, amount)                                     -- key: the name of a stack or the id of one single thing
local CollectionService = game:GetService("CollectionService")
local Values = require("@game/ReplicatedStorage/Kit/Values")
local Inventory = require("./Inventory")
local PlayerData = require("./PlayerData")
local Touch = require("./Touch")
local Wallet = require("./Wallet")

type Data = PlayerData.Data
export type Offer = {
	price: { [string]: number },
	sell: { [string]: number }?,
	thing: string?, -- the kind in the Inventory; the id of the offer when missing
	give: ((data: Data, amount: number) -> ...any)?, -- something else than a thing; `return false, "why"` refuses
	once: boolean?, -- nobody needs two of it
	most: number?, -- pieces at once, 99 when missing
	at: string?, -- Id of the shop he must stand at
}

local NEAR = 18 -- studs

local Shop = {}
local offers: { [string]: Offer } = {}

local function near(player: Player, id: string): boolean
	local place = Touch.where(player)
	for _, part in if place then CollectionService:GetTagged("Shop") else {} do
		if place and part:IsA("BasePart") and part:GetAttribute("Id") == id and Touch.distance(part, place) <= NEAR then
			return true
		end
	end
	return false
end

-- May he buy it right now? The screen can ask before it shows the button.
function Shop.reason(player: Player, id: string, amount: number): string?
	local offer, data = offers[id], PlayerData.get(player)
	if not offer then
		return "We do not sell that."
	elseif not data then
		return PlayerData.CLOSED
	elseif amount % 1 ~= 0 or amount < 1 or amount > (if offer.once then 1 else offer.most or 99) then
		return "That amount is not possible."
	elseif offer.once and not offer.give and Inventory.count(data, offer.thing or id) > 0 then
		return "You have this already."
	elseif offer.at and not near(player, offer.at) then
		return "Come closer to the shop."
	end
	for field, price in offer.price do
		if data[field] < price * amount then
			return `You need {price * amount - data[field]} more {field}.`
		end
	end
	return nil
end

function Shop.buy(player: Player, id: string, amount: number?): (boolean, string)
	local pieces = amount or 1
	local reason = Shop.reason(player, id, pieces)
	if reason then
		return false, reason
	end
	local offer = offers[id]
	local ok, say = PlayerData.update(player, function(data): (any, any) -- pays and gives in one step, nothing waits in between
		for field, price in offer.price do
			local paid, missing = Wallet.take(data, field, price * pieces)
			if not paid then
				return false, missing
			end
		end
		if offer.give then
			return offer.give(data, pieces)
		end
		return Inventory.add(data, offer.thing or id, pieces), "Your bag is full."
	end)
	if not ok then
		return false, tostring(say)
	end
	for field, price in offer.price do
		Wallet.note(player, field, -price * pieces, "Shop", id)
	end
	return true, "Thank you!"
end

-- Selling names exactly one thing of his own; kind and price follow from it here.
function Shop.sell(player: Player, key: string, amount: number?): (boolean, string)
	local data, pieces = PlayerData.get(player), amount or 1
	local thing = data and data.items[key]
	local kind = if type(thing) == "table" then thing.kind else key
	local pay: { [string]: number } = {}
	for id, one in offers do
		if (one.thing or id) == kind and one.sell then
			pay = one.sell
		end
	end
	if not data or not thing then
		return false, "This is not in your bag."
	elseif next(pay) == nil then
		return false, "Nobody buys this."
	end
	local ok, say = PlayerData.update(player, function(save): (any, any)
		if not Inventory.take(save, key, pieces) then
			return false, "You do not have so many."
		end
		for field, price in pay do
			Wallet.add(save, field, price * pieces)
		end
		return true, nil
	end)
	if not ok then
		return false, tostring(say)
	end
	for field, price in pay do
		Wallet.note(player, field, price * pieces, "Shop", kind)
	end
	return true, "Sold!"
end

function Shop.start(given: any)
	Values.expect(given, { price = { coins = 5 } }, "Shop")
	for id, offer in given :: { [string]: Offer } do
		for field, price in offer.price do
			if price % 1 ~= 0 or price < 0 then
				error(`Shop: the price of "{id}" is no whole number: {price} {field}`)
			elseif offer.sell and (offer.sell[field] or 0) > price then
				error(`Shop: "{id}" is bought back for more than it costs, that prints money`)
			end
		end
	end
	offers = given
end

return Shop

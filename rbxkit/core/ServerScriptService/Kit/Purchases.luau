--!strict
-- @part purchases | sells for Robux: goods and receipt in one save, "yes" to Roblox only when the store holds them | needs log, playerdata, policy
--
--	Purchases.start({
--		products = {                                               -- the ids come from Creator Hub; 0 = not made yet
--			coins500 = { id = 111 },
--			dragonEgg = { id = 222, chance = true },               -- something random: only where the policy allows it
--			coins500Gift = { id = 333, gift = "coins500" },        -- bought by one player, given to another
--		},
--		give = {                                                   -- inside an update: all or nothing, never waits
--			coins500 = function(data, buy) Wallet.add(data, "coins", 500) end,
--			dragonEgg = function(data, buy) return Loot.draw(data, "dragon") end,
--		},
--		after = function(player, buy, result) end,                 -- it is safe now: effects, thanks, statistics
--	})
--	local ok, say = Purchases.ask(player, "coins500")              -- our own checks, then the window of Roblox
--
-- A receipt comes again and again until we say yes, also on another server, also without a click in the game. That is why
-- its number lies in the save, beside the goods. In Studio a product with the id 0 is handed out without any window.
local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Log = require("./Log")
local PlayerData = require("./PlayerData")
local Policy = require("./Policy")

type Data = PlayerData.Data
export type Buy = { id: string, product: string, robux: number, from: string? } -- from: who sent it, for gifts
export type Product = { id: number, chance: boolean?, gift: string? }
export type Settings = {
	products: any, -- { [string]: Product }
	give: { [string]: (data: Data, buy: Buy) -> ...any },
	takeBack: { [string]: (data: Data) -> () }?, -- what a refund removes again
	allow: ((player: Player, name: string, data: Data) -> (boolean, string?))?, -- bag full, owned already ...
	after: ((player: Player, buy: Buy, result: any) -> ())?,
}
export type Note = { id: string, product: string, robux: number, at: number, from: string?, back: boolean? }

local KEPT = 150 -- receipts kept in a save
local PATIENCE = 30 -- seconds until "not yet"; Roblox brings the receipt again

local Purchases = {}
local settings: Settings
local names: { [number]: string } = {}
local open: { [string]: { buy: Buy, result: any } } = {} -- given in memory, not yet proven to be stored

local function find(data: Data, id: string): Note?
	for _, note: Note in (data._receipts or {}) :: { Note } do
		if note.id == id then
			return note
		end
	end
	return nil
end

local function write(data: Data, buy: Buy)
	local notes: { Note } = data._receipts or {}
	data._receipts = notes
	table.insert(notes, { id = buy.id, product = buy.product, robux = buy.robux, at = os.time(), from = buy.from })
	if #notes > KEPT then
		table.remove(notes, 1)
	end
end

-- Goods and receipt number in one step. Also true when this receipt was given before; false when nothing was given.
local function grant(player: Player, buy: Buy): boolean
	return (PlayerData.update(player, function(data)
		if find(data, buy.id) then
			return true
		end
		local gift = settings.products[buy.product].gift
		local receivers: { [string]: number } = data._giftTo or {}
		local result: any = "gift"
		if gift and receivers[buy.product] then
			local letters = data._outbox or {}
			data._outbox = letters
			table.insert(letters, { id = buy.id, product = gift, to = receivers[buy.product], from = player.DisplayName })
			receivers[buy.product] = nil
		else -- a gift whose receiver got lost goes to the buyer: he has paid
			result = settings.give[gift or buy.product](data, buy)
			if result == false then
				return false
			end
		end
		write(data, buy)
		open[buy.id] = { buy = buy, result = result }
		return true
	end))
end

-- Letters to the receivers of gifts: sent again at every visit until each is written. A receiver takes each letter once.
local function sendGiftsAsync(player: Player)
	local data = PlayerData.get(player)
	for _, letter: any in (if data then data._outbox else nil) or {} do
		if not PlayerData.postAsync(letter.to, "gift", letter) then
			return
		end
		PlayerData.update(player, function(save)
			for index, other in save._outbox do
				if other.id == letter.id then
					table.remove(save._outbox, index)
					return
				end
			end
		end)
	end
end

-- The way of every purchase: give, wait until the store holds it, show it, say yes.
local function handleAsync(player: Player, buy: Buy): boolean
	if not PlayerData.readyAsync(player) or not grant(player, buy) then
		return false
	end
	local safe = PlayerData.storedAsync(player, function(saved)
		return find(saved, buy.id) ~= nil
	end, PATIENCE)
	local waiting = open[buy.id]
	if safe and waiting then
		open[buy.id] = nil
		if settings.after and player.Parent == Players then
			task.spawn(settings.after, player, waiting.buy, waiting.result)
		end
		task.spawn(sendGiftsAsync, player)
	end
	return safe
end

local function receiptAsync(info: { [string]: any }): Enum.ReceiptDecision
	local name = names[info.ProductId]
	local player = Players:GetPlayerByUserId(info.PlayerId)
	if not name then
		Log.fail("Purchases", `a receipt for the unknown product {info.ProductId}: add it to the products, the player has paid`)
	elseif player and handleAsync(player, { id = info.PurchaseId, product = name, robux = info.CurrencySpent or 0 }) then
		return Enum.ReceiptDecision.Processed
	end
	return Enum.ReceiptDecision.NotProcessedYet
end

-- Opens the window of Roblox. false and a sentence when it makes no sense to ask for money now.
function Purchases.ask(player: Player, name: string): (boolean, string?)
	local product = settings.products[name]
	local data = PlayerData.get(player)
	if not product then
		return false, "We do not sell that."
	elseif not data then
		return false, PlayerData.CLOSED
	elseif not PlayerData.healthy() then
		return false, "The shop is closed for a moment, because saving does not work. Please try again later."
	elseif product.chance and not Policy.may(player, "paidChance") then
		return false, "Sorry, this item is unavailable in your region."
	elseif product.id == 0 and not RunService:IsStudio() then
		return false, "This is not for sale yet."
	end
	if settings.allow then
		local ok, say = settings.allow(player, name, data)
		if not ok then
			return false, say or PlayerData.BROKEN
		end
	end
	if product.id == 0 then
		local buy: Buy = { id = `test-{os.time()}-{math.random(1, 1_000_000_000)}`, product = name, robux = 0 }
		task.spawn(handleAsync, player, buy)
	else
		MarketplaceService:PromptProductPurchase(player, product.id)
	end
	return true, nil
end

-- The same for a gift. The receiver is stored first, because the receipt will not carry his name.
function Purchases.giftAsync(player: Player, name: string, receiver: number): (boolean, string?)
	local product = settings.products[name]
	if not product or not product.gift or receiver == player.UserId then
		return false, "This cannot be given away."
	end
	local ok, say = PlayerData.update(player, function(data)
		data._giftTo = data._giftTo or {}
		data._giftTo[name] = receiver
	end)
	if not ok then
		return false, say
	end
	local safe = PlayerData.storedAsync(player, function(saved)
		return saved._giftTo ~= nil and saved._giftTo[name] == receiver
	end, 10)
	if not safe then
		return false, "The shop is busy. Please try again."
	end
	return Purchases.ask(player, name)
end

-- What this player bought, newest last: to answer questions and to find the number of a refunded purchase.
function Purchases.list(player: Player): { Note }
	local data = PlayerData.get(player)
	return (if data then data._receipts else nil) or {}
end

-- Roblox tells the owner about refunds (webhook "Transaction Refunded"), not the server. This takes the goods back, also
-- from somebody who is not playing now.
function Purchases.refundAsync(userId: number, receiptId: string): boolean
	return PlayerData.postAsync(userId, "refund", { id = receiptId })
end

local function check(given: Settings)
	for name, product in given.products :: { [string]: Product } do
		local gives = product.gift or name
		if not given.give[gives] then
			error(`Purchases: "{name}" is for sale, but give.{gives} is missing`)
		elseif product.gift and given.products[product.gift] and given.products[product.gift].chance then
			error(`Purchases: "{name}" gives something random away; the policy of the receiver cannot be asked`)
		elseif names[product.id] then
			error(`Purchases: "{name}" and "{names[product.id]}" have the same id`)
		elseif product.id ~= 0 then
			names[product.id] = name
		end
	end
end

function Purchases.start(given: Settings)
	check(given)
	settings = given
	PlayerData.onPost("gift", function(data, letter, player)
		if find(data, letter.id) then
			return true -- the letter was sent twice
		elseif not given.give[letter.product] then
			return false -- this server is older than the gift: the letter stays
		end
		local buy = { id = letter.id, product = letter.product, robux = 0, from = letter.from }
		local result = given.give[letter.product](data, buy)
		if result == false then
			return false
		end
		write(data, buy)
		if given.after then
			task.defer(given.after, player, buy, result)
		end
		return true
	end)
	PlayerData.onPost("refund", function(data, letter)
		local note = find(data, letter.id)
		if note and not note.back then
			note.back = true
			local take = given.takeBack and given.takeBack[note.product]
			if take then
				take(data)
			end
		end
		return true
	end)
	PlayerData.onLoaded(sendGiftsAsync)
	MarketplaceService:BindReceiptHandler(Enum.ReceiptType.DeveloperProduct, receiptAsync)
end

return Purchases

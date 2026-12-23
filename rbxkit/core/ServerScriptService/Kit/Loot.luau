--!strict
-- @part loot | opens eggs, chests and drops: price, roll and thing in one step, honest chances, luck, certainty after bad luck | needs chances, playerdata, policy, wallet
--
--	Loot.start({
--		dragon = {
--			chances = Chances.new({ ... }, { sure = 50 }),               -- one table rolls, is shown and is tested
--			price = { coins = 100 },                                     -- missing: free, for drops the player earned
--			paid = true,                                                 -- Robux, or money that Robux can buy, is in the price
--			give = function(data, id) return Inventory.add(data, id, 1) end,   -- `false` when the bag is full
--		},
--	}, { luck = function(data) return if data.luckUntil > os.time() then 2 else 1 end })
--	local ok, id = Loot.open(player, "dragon")       -- "fox", or false and a sentence
--	local seen = Loot.show(player, "dragon")         -- lines with percent, note, promise: what he must see BEFORE he pays
--	inside an update (a purchase, a quest):          Loot.draw(data, "dragon")
--
-- The template needs `pity = {}`: the empty tries since the last rare thing. Earned drops need no shown chances, paid ones do.
local Chances = require("@game/ReplicatedStorage/Kit/Chances")
local PlayerData = require("./PlayerData")
local Policy = require("./Policy")
local Wallet = require("./Wallet")

type Data = PlayerData.Data
export type Set = {
	chances: Chances.Table,
	price: { [string]: number }?,
	paid: boolean?,
	give: (data: Data, id: string) -> ...any,
	owns: ((data: Data, id: string) -> boolean)?, -- for things that come only once
}
export type Shown = { lines: { Chances.Line }, note: string, promise: string?, price: { [string]: number }?, allowed: boolean }
export type Options = {
	luck: ((data: Data) -> number)?,
	roll: (() -> number)?, -- only for tests: a number from 0 up to 1
}

local Loot = {}
local sets: { [string]: Set } = {}
local luckOf: (data: Data) -> number = function()
	return 1
end
local random = Random.new()
local roll: () -> number = function()
	return random:NextNumber()
end

local function now(data: Data, name: string): Chances.Table
	local set = sets[name]
	local owned: { [string]: any } = {}
	for _, entry in set.chances.entries do
		if entry.once and set.owns and set.owns(data, entry.id) then
			owned[entry.id] = true
		end
	end
	return Chances.now(set.chances, { luck = luckOf(data), tries = data.pity[name] or 0, owned = owned })
end

-- Rolls and gives, for use inside PlayerData.update. The id, or `false` and a sentence; then nothing may be kept.
function Loot.draw(data: Data, name: string): (string | false, string?)
	local set = sets[name]
	if not set then
		error(`Loot knows no "{name}"`, 2)
	end
	local entry = Chances.pick(now(data, name), roll())
	if not entry then
		return false, "You have everything from this one."
	elseif set.give(data, entry.id) == false then
		return false, "Your bag is full."
	end
	data.pity[name] = if entry.rare then nil else (data.pity[name] or 0) + 1
	return entry.id, nil
end

-- Takes the price, rolls and gives, all or nothing. If the player leaves during the show, he has it already.
function Loot.open(player: Player, name: string): (boolean, string)
	local set = sets[name]
	if not set then
		return false, "There is no such thing."
	elseif set.paid and not Policy.may(player, "paidChance") then
		return false, "Sorry, this item is unavailable in your region."
	end
	local ok, answer = PlayerData.update(player, function(data): (any, any)
		for field, amount in set.price or {} do
			local paid, say = Wallet.take(data, field, amount)
			if not paid then
				return false, say
			end
		end
		return Loot.draw(data, name)
	end)
	if ok then
		for field, amount in set.price or {} do
			Wallet.note(player, field, -amount, "Shop", name)
		end
	end
	return ok, answer
end

-- What the player must see before he pays: every result with its number, as it is for him at this moment.
function Loot.show(player: Player, name: string): Shown?
	local set, data = sets[name], PlayerData.get(player)
	if not set or not data then
		return nil
	end
	return {
		lines = Chances.show(now(data, name)),
		note = Chances.NOTE,
		promise = Chances.promise(set.chances, data.pity[name] or 0),
		price = set.price,
		allowed = not set.paid or Policy.may(player, "paidChance"),
	}
end

function Loot.start(given: { [string]: Set }, options: Options?)
	sets = given
	luckOf = (options and options.luck) or luckOf
	roll = (options and options.roll) or roll
	PlayerData.need("pity", {}, "Loot")
end

return Loot

--!strict
-- @part wallet | gives and takes money of the game, never below zero, and tells the statistics where it came from | needs playerdata
--
--	Wallet.start({ coins = 1_000_000_000 })                          -- fields of the save, and the most a player can hold
--	Wallet.earn(player, "coins", 5, "Gameplay", "beach coin")        -- returns what fitted in
--	local ok, say = Wallet.spend(player, "coins", 30, "Shop", "boots")
--
--	inside an update:  Wallet.add(data, "coins", 5)   Wallet.take(data, "coins", 30)      and afterwards
--	Wallet.note(player, "coins", -30, "Shop", "boots")
--
-- The third word is one of Roblox: IAP (bought with Robux), Shop, Gameplay, ContextualPurchase, TimedReward, Onboarding.
-- Small amounts are gathered and reported once a minute: the statistics take only 120 + 20 x players messages a minute.
local AnalyticsService = game:GetService("AnalyticsService")
local Players = game:GetService("Players")
local PlayerData = require("./PlayerData")

type Data = PlayerData.Data
type Sum = { field: string, amount: number, reason: string, item: string }

local Wallet = {}
local most: { [string]: number } = {}
local sums: { [Player]: { [string]: Sum } } = {}

local function whole(amount: number): boolean
	return type(amount) == "number" and amount % 1 == 0 and amount >= 0 and amount < math.huge
end

-- Puts money in, up to the limit, and returns how much that was. For use inside PlayerData.update.
function Wallet.add(data: Data, field: string, amount: number): number
	if not most[field] or not whole(amount) then
		error(`Wallet.add: {tostring(amount)} {field}`, 2)
	end
	local before = data[field]
	data[field] = math.min(most[field], before + amount)
	return data[field] - before
end

-- Takes money, or nothing at all: false and what is missing.
function Wallet.take(data: Data, field: string, amount: number): (boolean, string?)
	if not most[field] or not whole(amount) then
		error(`Wallet.take: {tostring(amount)} {field}`, 2)
	elseif data[field] < amount then
		return false, `You need {amount - data[field]} more {field}.`
	end
	data[field] -= amount
	return true, nil
end

function Wallet.note(player: Player, field: string, amount: number, reason: string, item: string?)
	local mine = sums[player] or {}
	sums[player] = mine
	local name = `{field}/{amount > 0}/{reason}/{item}`
	local entry = mine[name] or { field = field, amount = 0, reason = reason, item = item or "" }
	mine[name] = entry
	entry.amount += amount
end

local function report(player: Player)
	local data = PlayerData.get(player)
	for _, entry in sums[player] or {} do
		if entry.amount ~= 0 then
			pcall(function()
				AnalyticsService:LogEconomyEvent(
					player,
					if entry.amount > 0 then Enum.AnalyticsEconomyFlowType.Source else Enum.AnalyticsEconomyFlowType.Sink,
					entry.field,
					math.abs(entry.amount),
					if data then data[entry.field] else 0,
					entry.reason,
					entry.item
				)
			end)
		end
	end
	sums[player] = nil
end

function Wallet.earn(player: Player, field: string, amount: number, reason: string, item: string?): number
	local ok, added = PlayerData.update(player, function(data)
		return Wallet.add(data, field, amount)
	end)
	if not ok then
		return 0
	end
	Wallet.note(player, field, added, reason, item)
	return added
end

function Wallet.spend(player: Player, field: string, amount: number, reason: string, item: string?): (boolean, string?)
	local ok, say = PlayerData.update(player, function(data)
		return Wallet.take(data, field, amount)
	end)
	if ok then
		Wallet.note(player, field, -amount, reason, item)
		return true, nil
	end
	return false, say
end

function Wallet.start(limits: any)
	for field, limit in limits :: { [string]: number } do
		most[field] = limit
		PlayerData.need(field, 0, "Wallet")
	end
	PlayerData.onLeaving(report)
	task.spawn(function()
		while true do
			task.wait(60)
			for player in table.clone(sums) do
				if player.Parent == Players then
					report(player)
				end
			end
		end
	end)
end

return Wallet

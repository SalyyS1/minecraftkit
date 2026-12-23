--!strict
-- Gives a player the coins he touches. Everybody has his own: a coin that Ana took still lies there for Ben.
-- The server decides: the coin exists, his body is near it (Touch measures that), and he does not have it yet. The player's
-- device only draws.
--	Coins.ids                 the names of all coins in the world
--	Coins.since(player)       when his round began (os.clock), nil when he came back in the middle of it
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

local Config = require("@game/ReplicatedStorage/Shared/Config/Coins")
local PlayerData = require("@game/ServerScriptService/Kit/PlayerData")
local Round = require("@game/ReplicatedStorage/Shared/Rules/Round")
local Steps = require("@game/ServerScriptService/Kit/Steps")
local Touch = require("@game/ServerScriptService/Kit/Touch")
local Wallet = require("@game/ServerScriptService/Kit/Wallet")

local Coins = {}
Coins.ids = {} :: { string }

local startedAt: { [Player]: number } = {}

-- The name of a coin is its place, so two coins can never have the same one, and copies made in Studio just work.
local function setId(coin: Instance)
	if coin:IsA("BasePart") then
		local id = `{math.round(coin.Position.X)}:{math.round(coin.Position.Z)}`
		if not table.find(Coins.ids, id) then
			table.insert(Coins.ids, id)
		end
		coin:SetAttribute("Id", id)
	end
end

function Coins.take(player: Player, coin: BasePart)
	local id = coin:GetAttribute("Id")
	local save = PlayerData.get(player)
	if type(id) ~= "string" or not save or save.found[id] then
		return
	end
	local firstCoin = next(save.found) == nil
	local ok, taken = PlayerData.update(player, function(data)
		if not Round.take(data :: any, id) then
			return false
		end
		Wallet.add(data, "coins", Config.pays)
		return true
	end)
	if not ok or not taken then
		return
	end
	Wallet.note(player, "coins", Config.pays, "Gameplay", "coin")
	Steps.done(player, "first coin")
	if firstCoin then
		startedAt[player] = os.clock()
	end
	if Round.missing(PlayerData.get(player) :: any, Coins.ids) == 0 then
		Steps.done(player, "all coins")
	end
end

function Coins.since(player: Player): number?
	return startedAt[player]
end

function Coins.forget(player: Player)
	startedAt[player] = nil
end

function Coins.start()
	for _, coin in CollectionService:GetTagged("Coin") do
		setId(coin)
	end
	CollectionService:GetInstanceAddedSignal("Coin"):Connect(setId)
	Touch.on("Coin", { again = 0.5, reach = Config.reach }, Coins.take)
	Players.PlayerRemoving:Connect(Coins.forget)
end

return Coins

--!strict
-- Opens the saves, the money and the first steps, before every other service. What is saved stands in Data/Template.luau.
--	in any service:  PlayerData.get(player), PlayerData.update(player, function(data) … end), Wallet.earn(player, "coins", 5, …)
local Migrations = require("../Data/Migrations")
local PlayerData = require("@game/ServerScriptService/Kit/PlayerData")
local Steps = require("@game/ServerScriptService/Kit/Steps")
local Template = require("../Data/Template")
local Wallet = require("@game/ServerScriptService/Kit/Wallet")

local Data = {}

function Data.start()
	PlayerData.start({ store = "Players", template = Template :: any, migrations = Migrations, private = {} })
	Wallet.start({ coins = 1_000_000_000 }) -- every kind of money, and the most a player can hold
	Steps.start({ "joined", "first coin", "all coins", "first light" }) -- shows where new players leave; only add at the end
end

return Data

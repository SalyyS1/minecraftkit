--!strict
-- The goal: whoever has all coins and steps into the place with the tag "Goal" lights the landmark for everybody.
-- What all may see stands in attributes of the landmark: LitUntil (time of the server) and LitBy (a name).
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

local Coins = require("./Coins")
local Config = require("@game/ReplicatedStorage/Shared/Config/Coins")
local Messages = require("@game/ReplicatedStorage/Shared/Messages")
local PlayerData = require("@game/ServerScriptService/Kit/PlayerData")
local Round = require("@game/ReplicatedStorage/Shared/Rules/Round")
local Steps = require("@game/ServerScriptService/Kit/Steps")
local Texts = require("@game/ReplicatedStorage/Shared/Content/Texts")
local Touch = require("@game/ServerScriptService/Kit/Touch")
local Wallet = require("@game/ServerScriptService/Kit/Wallet")

local Light = {}

local HINT_PAUSE = 30 -- seconds until a player hears again how many coins are missing; he crosses the place all the time
local lastHint: { [Player]: number } = {}

local function lightUp(player: Player)
	local landmark = CollectionService:GetTagged("Landmark")[1]
	if landmark then
		landmark:SetAttribute("LitBy", player.DisplayName)
		landmark:SetAttribute("LitUntil", workspace:GetServerTimeNow() + Config.burns)
	end
	for _, other in Players:GetPlayers() do
		if other ~= player then
			Messages.notice:send(other, Round.fill(Texts.other, { name = player.DisplayName }), "info")
		end
	end
end

function Light.reach(player: Player)
	local save = PlayerData.get(player)
	if not save then
		return
	end
	local missing = Round.missing(save :: any, Coins.ids)
	if missing > 0 then
		if missing < #Coins.ids and os.clock() - (lastHint[player] or -HINT_PAUSE) >= HINT_PAUSE then
			lastHint[player] = os.clock()
			Messages.notice:send(player, Round.fill(Texts.missing, { coins = missing }), "info")
		end
		return
	end
	local since = Coins.since(player)
	local seconds = if since then os.clock() - since else nil
	local reward = 0
	local ok, outcome = PlayerData.update(player, function(data)
		local result = Round.finish(data :: any, Coins.ids, seconds)
		if result ~= "early" then
			reward = Config.bonus + (if result == "best" then Config.record else 0)
			Wallet.add(data, "coins", reward)
		end
		return result
	end)
	local text = (Texts :: any)[outcome]
	if ok and text then
		Wallet.note(player, "coins", reward, "Gameplay", "light")
		Steps.done(player, "first light")
		Coins.forget(player)
		local best = (PlayerData.get(player) :: any).best
		Messages.notice:send(player, Round.fill(text, { time = Round.clock(seconds or 0), time2 = Round.clock(best) }), "good")
		lightUp(player)
	end
end

function Light.start()
	Touch.on("Goal", { again = 1 }, Light.reach)
	Players.PlayerRemoving:Connect(function(player)
		lastHint[player] = nil
	end)
end

return Light

--!strict
-- @part policy | what a player may be offered where he lives and at his age: chance for money, trade, adverts | needs log
--
--	Policy.start()
--	if Policy.may(player, "paidChance") then ... end     -- eggs, wheels, lucky boxes that cost Robux or bought money
--	if Policy.may(a, "trade") and Policy.may(b, "trade") then ... end
--
-- The names: paidChance, trade, ads, share, subscription. While the answer is unknown it is always "no": then offer the
-- thing itself for a fixed price, or hide the offer. The answer belongs to this player alone; never show it to others.
-- Rules: https://create.roblox.com/docs/production/monetization/paid-random-items (read 18 December 2026)
local Players = game:GetService("Players")
local PolicyService = game:GetService("PolicyService")
local Log = require("./Log")

export type Offer = "paidChance" | "trade" | "ads" | "share" | "subscription"

local Policy = {}
local answers: { [Player]: { [string]: any } } = {}
local asking: { [Player]: boolean } = {}
local asked: { [Player]: number } = {}

local AGAIN = 60 -- seconds until a failed question is asked again

local function askAsync(player: Player)
	if asking[player] then
		return
	end
	asking[player] = true
	asked[player] = os.clock()
	for try = 1, 4 do
		local ok, answer = pcall(function()
			return PolicyService:GetPolicyInfoForPlayerAsync(player)
		end)
		if ok and type(answer) == "table" then
			answers[player] = if player.Parent == Players then answer else nil
			break
		elseif player.Parent ~= Players then
			break
		elseif try == 4 then
			Log.warn("Policy", `no answer for a player, so paid chance and trade stay off for him: {answer}`)
		else
			task.wait(2 ^ try)
		end
	end
	asking[player] = nil
end

function Policy.may(player: Player, offer: Offer): boolean
	local answer = answers[player]
	if not answer then
		if player.Parent == Players and os.clock() - (asked[player] or -math.huge) > AGAIN then
			task.spawn(askAsync, player)
		end
		return false
	elseif offer == "paidChance" then
		return answer.ArePaidRandomItemsRestricted == false
	elseif offer == "trade" then
		return answer.IsPaidItemTradingAllowed == true
	elseif offer == "ads" then
		return answer.AreAdsAllowed == true
	elseif offer == "share" then
		return answer.IsContentSharingAllowed == true
	elseif offer == "subscription" then
		return answer.IsEligibleToPurchaseSubscription == true
	end
	error(`Policy knows no offer "{offer}"`, 2)
end

function Policy.start()
	Players.PlayerRemoving:Connect(function(player)
		answers[player], asked[player], asking[player] = nil, nil, nil
	end)
	Players.PlayerAdded:Connect(askAsync)
	for _, player in Players:GetPlayers() do
		task.spawn(askAsync, player)
	end
end

return Policy

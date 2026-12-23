--!strict
-- @part daily | a present for coming back: a calendar that waits for the player and never throws him back to day one | needs dailyrules, playerdata
--
--	Daily.start({ { coins = 50 }, { coins = 80 }, { coins = 120 }, { gems = 5 } }, function(data, gift, day)
--		data.coins += gift.coins or 0                               -- inside an update
--	end)
--	local state = Daily.look(player)                                -- ready, left (seconds), day, row, gift
--	local ok, say = Daily.claim(player)
--
-- When a present is ready and which one stands in DailyRules, so the screen can show it from the save without any message.
-- Only the clock of the server counts. The template needs `daily = { at = 0, day = 0, row = 0 }`.
local DailyRules = require("@game/ReplicatedStorage/Kit/DailyRules")
local PlayerData = require("./PlayerData")

type Data = PlayerData.Data
local Daily = {}
local gifts: { any } = {}
local give: (data: Data, gift: any, day: number) -> ...any

function Daily.state(data: Data, now: number): DailyRules.State
	return DailyRules.state(data.daily, gifts, now)
end

function Daily.use(data: Data, now: number): (boolean, any)
	local state = Daily.state(data, now)
	if not state.ready then
		return false, "Your next present is not ready yet."
	elseif give(data, state.gift, state.day) == false then
		return false, "You have no room for this present."
	end
	data.daily = { at = now, day = state.day, row = state.row + 1 }
	return true, state.gift
end

function Daily.look(player: Player): DailyRules.State?
	local data = PlayerData.get(player)
	return if data then Daily.state(data, os.time()) else nil
end

function Daily.claim(player: Player): (boolean, any)
	local gift: any = nil
	local ok, say = PlayerData.update(player, function(data): (any, any)
		local fine, answer = Daily.use(data, os.time())
		gift = answer
		return fine, answer
	end)
	return ok, if ok then gift else say
end

function Daily.start(calendar: any, how: (data: Data, gift: any, day: number) -> ...any)
	if #calendar == 0 then
		error("Daily needs at least one present")
	end
	gifts, give = calendar, how
	PlayerData.need("daily", {}, "Daily")
end

return Daily

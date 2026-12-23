--!strict
-- @part steps | the first steps of a new player, reported to the official funnel: shows where people leave | needs playerdata
-- Name them before anything else is built; they are the most valuable numbers a young game has.
--
--	Steps.start({ "joined", "first coin", "first buy", "second zone" })    -- in this order, up to 100; never reorder later
--	Steps.done(player, "first coin")                                        -- call it as often as it happens, it counts once
--	Steps.report(player)                                                    -- { { name = "joined", at = 0.4 }, ... } in seconds
--
-- "joined" is reported by itself when the save is open. Creator Hub shows the funnel after a day, only from published games
-- (not from Studio). Aim: the first success before the first minute is over. The template needs `steps = {}`.
local AnalyticsService = game:GetService("AnalyticsService")
local Players = game:GetService("Players")
local PlayerData = require("./PlayerData")

local Steps = {}
local names: { string } = {}
local began: { [Player]: number } = {}

function Steps.done(player: Player, name: string)
	local index = table.find(names, name)
	if not index then
		error(`there is no step "{name}" in Steps.start`, 2)
	end
	local data = PlayerData.get(player)
	if not data or data.steps[name] then
		return
	end
	local ok = PlayerData.update(player, function(save)
		save.steps[name] = math.floor((os.clock() - (began[player] or os.clock())) * 10) / 10
	end)
	if ok then
		pcall(function()
			AnalyticsService:LogOnboardingFunnelStepEvent(player, index, name)
		end)
	end
end

-- The steps of this player in their order with the second of the visit in which each was done. For tests with a clock.
function Steps.report(player: Player): { { name: string, at: number } }
	local data, list = PlayerData.get(player), {}
	for _, name in names do
		if data and data.steps[name] then
			table.insert(list, { name = name, at = data.steps[name] })
		end
	end
	return list
end

function Steps.start(given: { string })
	if #given > 100 then
		error("a funnel has at most 100 steps")
	end
	names = given
	PlayerData.need("steps", {}, "Steps")
	local function join(player: Player)
		began[player] = os.clock()
	end
	Players.PlayerAdded:Connect(join)
	Players.PlayerRemoving:Connect(function(player)
		began[player] = nil
	end)
	for _, player in Players:GetPlayers() do
		join(player)
	end
	PlayerData.onLoaded(function(player)
		if table.find(names, "joined") then
			Steps.done(player, "joined")
		end
	end)
end

return Steps

--!strict
-- @part achievements | things to be proud of for ever: counted in the save, with a badge of Roblox when there is one | needs log, playerdata, values
--
--	Achievements.start({
--		firstWin = { text = "Win a round", count = "wins", need = 1, badge = 0 },     -- 0: the badge is not made yet
--		champion = { text = "Win 100 rounds", count = "wins", need = 100, badge = 123, gift = { gems = 10 } },
--	}, { give = function(data, gift) data.gems += gift.gems end, reached = function(player, id) end })
--	Achievements.note(player, "wins", 1)          -- adds
--	Achievements.best(player, "height", 250)      -- keeps the largest
--
-- The game works without any badge. Five new badges a day are free, each further one costs 100 Robux: ask the owner before
-- one is made. A badge that could not be given is tried again at the next visit. The template needs `counts = {}` and
-- `achieved = {}`.
local BadgeService = game:GetService("BadgeService")
local Values = require("@game/ReplicatedStorage/Kit/Values")
local Log = require("./Log")
local PlayerData = require("./PlayerData")

type Data = PlayerData.Data
export type Goal = { text: string, count: string, need: number, badge: number?, gift: any? }
export type Settings = {
	give: ((data: Data, gift: any, id: string) -> ())?,
	reached: ((player: Player, id: string, goal: Goal) -> ())?,
}

local Achievements = {}
local goals: { [string]: Goal } = {}
local settings: Settings = {}

local function awardAsync(player: Player, id: string)
	local badge = goals[id].badge
	if not badge or badge == 0 then
		return
	end
	local ok, problem = pcall(function()
		return BadgeService:AwardBadgeAsync(player.UserId, badge)
	end)
	if ok then
		PlayerData.update(player, function(data)
			data.achieved[id] = 2 -- 1: reached, 2: the badge is there too
		end)
	else
		Log.warn("Achievements", `the badge of "{id}" could not be given: {problem}`)
	end
end

-- For use inside an update: raises or replaces a count and returns the goals that were reached by it.
function Achievements.count(data: Data, what: string, value: number, keepBest: boolean?): { string }
	local before = data.counts[what] or 0
	local after = if keepBest then math.max(before, value) else before + value
	data.counts[what] = after
	local new, give = {}, settings.give
	for id, goal in goals do
		if goal.count == what and after >= goal.need and not data.achieved[id] then
			data.achieved[id] = 1
			if goal.gift and give then
				give(data, goal.gift, id)
			end
			table.insert(new, id)
		end
	end
	return new
end

local function note(player: Player, what: string, value: number, keepBest: boolean)
	local ok, new = PlayerData.update(player, function(data)
		return Achievements.count(data, what, value, keepBest)
	end)
	if not ok then
		return
	end
	local reached = settings.reached
	for _, id in new do
		if reached then
			task.spawn(reached, player, id, goals[id])
		end
		task.spawn(awardAsync, player, id)
	end
end

function Achievements.note(player: Player, what: string, amount: number?)
	note(player, what, amount or 1, false)
end

function Achievements.best(player: Player, what: string, value: number)
	note(player, what, value, true)
end

function Achievements.start(given: any, how: Settings?)
	Values.expect(given, { text = "Win a round", count = "wins", need = 1 }, "Achievements")
	goals, settings = given, how or {}
	PlayerData.need("counts", {}, "Achievements")
	PlayerData.need("achieved", {}, "Achievements")
	PlayerData.onLoaded(function(player, data)
		for id, state in data.achieved do
			if state == 1 and goals[id] then
				awardAsync(player, id)
			end
		end
	end)
end

return Achievements

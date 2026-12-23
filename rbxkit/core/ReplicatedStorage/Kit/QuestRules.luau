--!strict
-- @part questrules | which tasks are open today and how far somebody is; the same on the server and on the screen | needs season
-- Pure: no Roblox service is used. Quests on the server uses it, and the screen can draw the same list from the save:
--
--	RULES = { today = 3, week = 2 }                       -- so many of the daily and weekly tasks are open at once
--	for _, quest in QuestRules.list(QUESTS, MyData.get("quests"), workspace:GetServerTimeNow(), RULES) do
--		print(quest.id, quest.text, quest.have, quest.need, quest.done, quest.taken, quest.ends)
--	end
--
-- Which ones are open follows from the date alone, so all servers and all screens agree and nothing has to be sent.
local Season = require("./Season")

export type Quest = { text: string, count: string, need: number, gift: any, every: ("day" | "week")?, [string]: any }
export type Rules = any -- { today: number?, week: number? }
export type State = { id: string, text: string, have: number, need: number, done: boolean, taken: boolean, ends: number? }

local LENGTH = { day = 86400, week = 7 * 86400 }
local SHIFT = { day = 0, week = 4 * 86400 } -- weeks begin on Monday

local QuestRules = {}

local function window(every: string, now: number): Season.Window
	return Season.window(now, LENGTH[every], SHIFT[every])
end

-- The ids that are open now with the number of their day or week: all without `every`, and the chosen ones.
function QuestRules.open(quests: any, now: number, rules: Rules): { [string]: number }
	local open: { [string]: number } = {}
	local pools: { [string]: { string } } = { day = {}, week = {} }
	for id, quest: Quest in quests do
		if quest.every then
			table.insert(pools[quest.every], id)
		else
			open[id] = 0
		end
	end
	for every, pool in pools do
		table.sort(pool) -- the order of a table with names is not the same on every server
		local turn = window(every, now).number
		for _, id in Season.pick(pool, if every == "day" then rules.today or 3 else rules.week or 2, turn) do
			open[id] = turn
		end
	end
	return open
end

-- `saved` is the field `quests` of a save, or nil while it is on its way.
function QuestRules.list(quests: any, saved: any, now: number, rules: Rules): { State }
	local list: { State } = {}
	for id, turn in QuestRules.open(quests, now, rules) do
		local quest: Quest, mine = quests[id], if saved then saved[id] else nil
		local fresh = mine == nil or mine.turn ~= turn -- progress of another day is worth nothing
		table.insert(list, {
			id = id,
			text = quest.text,
			have = if fresh then 0 else mine.have,
			need = quest.need,
			done = not fresh and mine.have >= quest.need,
			taken = not fresh and mine.taken == true,
			ends = if quest.every then window(quest.every, now).ends else nil,
		})
	end
	table.sort(list, function(a: State, b: State)
		return a.id < b.id
	end)
	return list
end

return QuestRules

--!strict
-- @part quests | tasks as data: count what happens, claim the reward, new ones each day the same for everybody | needs playerdata, questrules, values
--
--	Quests.start({
--		first = { text = "Pick up 10 coins", count = "coin", need = 10, gift = { coins = 25 } },             -- once
--		race = { text = "Finish a race", count = "race", need = 1, gift = { coins = 40 }, every = "day" },   -- one of today's
--		boss = { text = "Defeat 5 bosses", count = "boss", need = 5, gift = { gems = 3 }, every = "week" },
--	}, { today = 3, week = 2, give = function(data, gift, id) data.coins += gift.coins or 0 end })
--	Quests.note(player, "coin", 1)                 -- whenever it happens; the quests find out themselves whom it concerns
--	local ok, gift = Quests.claim(player, "race")
--	for _, quest in Quests.list(player) do ... end -- id, text, have, need, done, taken, ends
--
-- Which daily tasks are open follows from the date, so nothing has to be reset. Progress of a day that is over is worth
-- nothing, but a finished task of yesterday can still be claimed until its next turn. The template needs `quests = {}`.
local QuestRules = require("@game/ReplicatedStorage/Kit/QuestRules")
local Values = require("@game/ReplicatedStorage/Kit/Values")
local PlayerData = require("./PlayerData")

type Data = PlayerData.Data
export type Settings = { today: number?, week: number?, give: (data: Data, gift: any, id: string) -> ...any }

local Quests = {}
local quests: { [string]: QuestRules.Quest } = {}
local settings: Settings

local known: { [string]: number }, knownDay = {}, -1 -- a coin is counted many times a second, the date changes once a day

function Quests.open(now: number): { [string]: number }
	if now // 86400 ~= knownDay then
		known, knownDay = QuestRules.open(quests, now, settings), now // 86400
	end
	return known
end

function Quests.count(data: Data, what: string, amount: number, now: number)
	for id, turn in Quests.open(now) do
		local quest = quests[id]
		if quest.count == what then
			local mine = data.quests[id]
			if not mine or mine.turn ~= turn then
				mine = { have = 0, turn = turn }
				data.quests[id] = mine
			end
			if not mine.taken then
				mine.have = math.min(quest.need, mine.have + amount)
			end
		end
	end
end

function Quests.note(player: Player, what: string, amount: number?)
	PlayerData.update(player, function(data)
		Quests.count(data, what, amount or 1, os.time())
	end)
end

function Quests.use(data: Data, id: string): (boolean, any)
	local quest, mine = quests[id], data.quests[id]
	if not quest then
		return false, "This task does not exist."
	elseif not mine or mine.have < quest.need then
		return false, "Not finished yet."
	elseif mine.taken then
		return false, "You have this reward already."
	elseif settings.give(data, quest.gift, id) == false then
		return false, "You have no room for this reward."
	end
	mine.taken = true
	return true, quest.gift
end

function Quests.claim(player: Player, id: string): (boolean, any)
	local gift: any = nil
	local ok, say = PlayerData.update(player, function(data): (any, any)
		local fine, answer = Quests.use(data, id)
		gift = answer
		return fine, answer
	end)
	return ok, if ok then gift else say
end

function Quests.list(player: Player): { QuestRules.State }
	local data = PlayerData.get(player)
	return if data then QuestRules.list(quests, data.quests, os.time(), settings) else {}
end

function Quests.start(given: any, how: Settings)
	Values.expect(given, { text = "Win a race", count = "race", need = 1, gift = {} }, "Quests")
	quests, settings, knownDay = given, how, -1
	for id, quest in quests do
		if quest.need % 1 ~= 0 or quest.need < 1 then
			error(`Quests: "{id}" needs a whole number from 1 on`)
		end
	end
	PlayerData.need("quests", {}, "Quests")
end

return Quests

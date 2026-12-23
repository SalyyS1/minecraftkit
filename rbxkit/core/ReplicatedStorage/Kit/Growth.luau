--!strict
-- @part growth | things that grow by the clock, also while the player is away: plants, ovens, eggs, income | needs
-- A save keeps when something began, never a counter that somebody has to raise. `now` is os.time() of the server.
--
--	KINDS = { turnip = { stages = { 60, 60, 120 }, dry = 300 } }   -- seconds per stage; without water it waits after 300
--	data.pots["3"] = Growth.plant("turnip", now)
--	Growth.water(data.pots["3"], KINDS, now)
--	local plant = Growth.look(data.pots["3"], KINDS, now)          -- stage 1 to 4, ripe, seconds left, thirsty
--	local coins, seconds = Growth.away(data.seenAt, now, 2.5, { share = 0.5, longest = 8 * 3600 })   -- income while away
--
-- The device shows the same picture with workspace:GetServerTimeNow(), nothing has to be sent every second.
export type Kind = { stages: { number }, dry: number? }
export type Plant = { kind: string, at: number, grown: number, wet: number? }
export type Look = { stage: number, ripe: boolean, left: number, thirsty: boolean, part: number }

local Growth = {}

function Growth.plant(kind: string, now: number): Plant
	return { kind = kind, at = now, grown = 0, wet = now }
end

-- Seconds of growth so far. A plant that needs water stops when the last watering is `dry` seconds old.
local function grown(plant: Plant, kind: Kind, now: number): number
	local dry = kind.dry
	if not dry then
		return plant.grown + math.max(0, now - plant.at)
	end
	return plant.grown + math.max(0, math.min(now, (plant.wet or plant.at) + dry) - plant.at)
end

function Growth.look(plant: Plant, kinds: any, now: number): Look
	local kind: Kind? = kinds[plant.kind]
	if not kind then
		return { stage = 1, ripe = false, left = math.huge, thirsty = false, part = 0 } -- a kind of another version: it waits
	end
	local seconds, all = grown(plant, kind, now), 0
	local stage = 1
	for _, length in kind.stages do
		all += length
		if seconds >= all then
			stage += 1
		end
	end
	return {
		stage = stage,
		ripe = seconds >= all,
		left = math.max(0, all - seconds),
		thirsty = kind.dry ~= nil and seconds < all and now >= (plant.wet or plant.at) + kind.dry,
		part = math.min(1, seconds / all),
	}
end

function Growth.water(plant: Plant, kinds: any, now: number)
	local kind: Kind? = kinds[plant.kind]
	if kind then
		plant.grown = grown(plant, kind, now)
		plant.at, plant.wet = now, now
	end
end

-- Something makes it faster (fertiliser, a friend): adds seconds of growth.
function Growth.hurry(plant: Plant, seconds: number)
	plant.grown += math.max(0, seconds)
end

-- What came in while the player was away: whole money and the seconds that counted. A clock that runs backwards gives 0.
function Growth.away(since: number, now: number, perSecond: number, rule: { share: number, longest: number, least: number? }): (number, number)
	local seconds = if since > 0 then math.clamp(now - since, 0, rule.longest) else 0
	if seconds < (rule.least or 60) then
		return 0, 0
	end
	return math.floor(seconds * perSecond * rule.share), seconds
end

return Growth

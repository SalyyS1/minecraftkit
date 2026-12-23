--!strict
-- The rules of the collecting game as plain functions. Nothing of Roblox is used in here, so tests/round.test.luau can play
-- a thousand rounds in a moment.
--	Round.take(save, "12:40")            -- true when this coin was still missing
--	Round.missing(save, ids)             -- how many of these coins are not found yet
--	Round.finish(save, ids, 74)          -- "early", "first", "best", "slower" or "paused"
-- It does not know where a player stands; that question belongs to Services/Coins.
export type Save = { found: { [string]: boolean }, rounds: number, best: number }

local Round = {}

function Round.take(save: Save, id: string): boolean
	if save.found[id] then
		return false
	end
	save.found[id] = true
	return true
end

function Round.missing(save: Save, ids: { string }): number
	local count = 0
	for _, id in ids do
		if not save.found[id] then
			count += 1
		end
	end
	return count
end

-- seconds: how long the round took; nil when there was a break in it, then the time does not count.
function Round.finish(save: Save, ids: { string }, seconds: number?): "early" | "first" | "best" | "slower" | "paused"
	if #ids == 0 or Round.missing(save, ids) > 0 then
		return "early"
	end
	save.found = {}
	save.rounds += 1
	if not seconds or seconds ~= seconds or seconds <= 0 then
		return "paused"
	end
	local before = save.best
	if before > 0 and seconds >= before then
		return "slower"
	end
	save.best = seconds
	return if before > 0 then "best" else "first"
end

-- 74.6 -> "1:14"
function Round.clock(seconds: number): string
	local whole = math.max(0, math.floor(seconds))
	return string.format("%d:%02d", whole // 60, whole % 60)
end

-- "Your time: {time}", { time = "1:14" } -> "Your time: 1:14"
function Round.fill(text: string, values: { [string]: any }): string
	return (string.gsub(text, "{(%w+)}", function(name)
		return if values[name] == nil then "{" .. name .. "}" else tostring(values[name])
	end))
end

return Round

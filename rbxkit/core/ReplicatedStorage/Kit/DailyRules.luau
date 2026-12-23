--!strict
-- @part dailyrules | when the next present is ready and which one it is; the same on the server and on the screen | needs
-- Pure: no Roblox service is used. Daily on the server uses it, the screen reads the same from the save:
--
--	local state = DailyRules.state(MyData.get("daily"), GIFTS, workspace:GetServerTimeNow())
--	state.ready   state.next (server time)   state.place (1 to #GIFTS: the present to take, or the one just taken)   state.row
--
-- The next present is ready 20 hours after the last one, so somebody who plays every day after school is never too early.
-- `row` counts visits in a row; one missed day (48 hours) does not break it, and the calendar itself never goes back.
export type State = { ready: boolean, next: number, left: number, day: number, place: number, row: number, gift: any }

local WAIT = 20 * 3600
local KEEP = 48 * 3600

local DailyRules = {}

-- `saved` is { at, day, row } of the save, or nil while it is on its way: then nothing is ready.
function DailyRules.state(saved: any, gifts: any, now: number): State
	local mine = saved or { at = now, day = 0, row = 0 }
	local left = math.max(0, mine.at + WAIT - now)
	local ready = left == 0
	return {
		ready = ready,
		next = mine.at + WAIT,
		left = left,
		day = mine.day + 1, -- number of the next present; after the last one the calendar begins again
		place = (if ready then mine.day else math.max(0, mine.day - 1)) % #gifts + 1,
		row = if now - mine.at <= KEEP then mine.row else 0,
		gift = gifts[mine.day % #gifts + 1],
	}
end

return DailyRules

--!strict
-- @part season | shops and events that change by the clock: every server and every device agrees, nothing is stored | needs
-- `now` is os.time() on the server and workspace:GetServerTimeNow() on a device. All times are UTC.
--
--	local window = Season.window(now, 3600)                      -- number, begins, ends: the hour we are in
--	local offer = Season.pick(ITEMS, 3, window.number)           -- the same three things for everybody in this hour
--	Season.active(EVENTS, now)                                   -- { winter = secondsLeft }
--	    EVENTS = { winter = { from = "2026-12-18", to = "2027-01-05 18:00" }, rush = { every = 7 * 86400, lasts = 7200, shift = 5 * 86400 } }
--
-- A countdown that starts again for the same offer is forbidden by Roblox; one that ends with a real change is fine.
export type Window = { number: number, begins: number, ends: number }
export type Event = { from: string?, to: string?, every: number?, lasts: number?, shift: number? }

local Season = {}

function Season.window(now: number, length: number, shift: number?): Window
	local number = math.floor((now - (shift or 0)) / length)
	return { number = number, begins = number * length + (shift or 0), ends = (number + 1) * length + (shift or 0) }
end

-- The same two numbers always give the same number from 0 up to 1. Good enough to choose with, not to guess-proof prizes.
function Season.dice(number: number, salt: number): number
	local mix = bit32.bxor(bit32.band(number, 0xFFFFFFFF), bit32.band(salt * 40503 + 0x9E37, 0xFFFFFFFF))
	for _ = 1, 3 do
		mix = bit32.bxor(mix, bit32.lshift(mix, 13))
		mix = bit32.bxor(mix, bit32.rshift(mix, 17))
		mix = bit32.bxor(mix, bit32.lshift(mix, 5))
		mix = bit32.band(mix + 0x6D2B79F5, 0xFFFFFFFF)
	end
	return mix / 4294967296
end

-- `count` different members of the list, the same everywhere for the same number. `weight` of a member is optional.
function Season.pick<T>(list: { T }, count: number, number: number): { T }
	local rest, chosen = table.clone(list), {}
	for turn = 1, math.min(count, #list) do
		local all = 0
		for _, member: any in rest do
			all += if type(member) == "table" and member.weight then member.weight else 1
		end
		local left = Season.dice(number, turn) * all
		for index, member: any in rest do
			left -= if type(member) == "table" and member.weight then member.weight else 1
			if left < 0 or index == #rest then
				table.insert(chosen, table.remove(rest, index) :: T)
				break
			end
		end
	end
	return chosen
end

-- "2026-12-24" or "2026-12-24 18:30" as seconds, UTC.
function Season.time(text: string): number
	local year, month, day, hour, minute = string.match(text, "^(%d%d%d%d)%-(%d%d)%-(%d%d) ?(%d*):?(%d*)$")
	if not year then
		error(`"{text}" is no date like 2026-12-24 or 2026-12-24 18:30`, 2)
	end
	local y, m = tonumber(year) :: number, tonumber(month) :: number
	y -= if m <= 2 then 1 else 0 -- days since 1970, the year beginning in March
	local era = y // 400
	local inEra = y - era * 400
	local inYear = (153 * (m + (if m > 2 then -3 else 9)) + 2) // 5 + (tonumber(day) :: number) - 1
	local days = era * 146097 + inEra * 365 + inEra // 4 - inEra // 100 + inYear - 719468
	return days * 86400 + (tonumber(hour) or 0) * 3600 + (tonumber(minute) or 0) * 60
end

-- Which events run now, with the seconds that are left.
function Season.active(events: any, now: number): { [string]: number }
	local running = {}
	for name, event in events :: { [string]: Event } do
		if event.every and event.lasts then
			local window = Season.window(now, event.every, event.shift)
			local left = window.begins + event.lasts - now
			if left > 0 then
				running[name] = left
			end
		elseif event.from and event.to then
			local begins, ends = Season.time(event.from), Season.time(event.to)
			if now >= begins and now < ends then
				running[name] = ends - now
			end
		else
			error(`the event "{name}" needs from and to, or every and lasts`, 2)
		end
	end
	return running
end

return Season

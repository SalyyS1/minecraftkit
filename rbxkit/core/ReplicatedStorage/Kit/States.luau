--!strict
-- @part states | sits, slower, busy, hidden: each with an end; the strongest counts, they never add up | needs
-- For players, enemies and things. No Roblox service is used, `now` comes from outside.
--
--	local states = States.new()
--	states:put(one, "sits", 1.2, now, 0)             -- 0: the pace while it lasts; without it the state says nothing about walking
--	states:put(one, "slower", 3, now, 0.5)           -- half as fast
--	states:put(tower, "busy", 2.5, now)
--	states:is(tower, "busy", now)                    -- true until 2.5 s are over
--	states:pace(one, now)                            -- 0 while he sits, then 0.5, then 1
--	states:next(one, now)                            -- when something changes the next time, math.huge when nothing will
--	states:clear(one, "sits")     states:forget(one)
--
-- Two slow ones of a half are a half, not a quarter: somebody hit by five players must still be able to play. A state put
-- twice is not longer than the longest of them. Below 1 the slowest counts; faster ones count only when nothing holds him.
export type Control = {
	put: (self: Control, who: any, name: string, seconds: number, now: number, pace: number?) -> (),
	is: (self: Control, who: any, name: string, now: number) -> boolean,
	till: (self: Control, who: any, name: string, now: number) -> number?,
	pace: (self: Control, who: any, now: number) -> number,
	next: (self: Control, who: any, now: number) -> number,
	clear: (self: Control, who: any, name: string) -> (),
	forget: (self: Control, who: any) -> (),
}
type Mark = { till: number, pace: number? }

local States = {}

function States.new(): Control
	local people: { [any]: { [string]: { Mark } } } = {}
	local self = {} :: Control

	-- Those of one name that last at this moment. It may be asked about later ones too, so nothing is thrown away here.
	local function living(who: any, name: string, now: number): { Mark }
		local found = {}
		local mine: { [string]: { Mark } } = people[who] or {}
		for _, mark in mine[name] or {} :: { Mark } do
			if mark.till > now + 1e-9 then
				table.insert(found, mark)
			end
		end
		return found
	end

	function self:put(who, name, seconds, now, pace)
		if not (seconds > 0) then
			return
		end
		local list, till = living(who, name, now), now + seconds
		for index = #list, 1, -1 do
			local old = list[index]
			if old.pace == pace then
				if old.till >= till then
					return -- the same lasts longer already
				end
				table.remove(list, index)
			end
		end
		table.insert(list, { till = till, pace = pace })
		local mine = people[who] or {}
		people[who], mine[name] = mine, list
	end
	function self:is(who, name, now)
		return #living(who, name, now) > 0
	end
	function self:till(who, name, now)
		local last = 0
		for _, mark in living(who, name, now) do
			last = math.max(last, mark.till)
		end
		return if last > 0 then last else nil
	end
	function self:pace(who, now)
		local least, most = 1, 1
		for name in people[who] or {} do
			for _, mark in living(who, name, now) do
				local own = mark.pace or 1
				least, most = math.min(least, own), math.max(most, own)
			end
		end
		return if least < 1 then least else most
	end
	function self:next(who, now)
		local soon = math.huge
		for name in people[who] or {} do
			for _, mark in living(who, name, now) do
				soon = math.min(soon, mark.till)
			end
		end
		return soon
	end
	function self:clear(who, name)
		local mine = people[who]
		if mine then
			mine[name] = nil
			if next(mine) == nil then
				people[who] = nil
			end
		end
	end
	function self:forget(who)
		people[who] = nil
	end
	return self
end

return States

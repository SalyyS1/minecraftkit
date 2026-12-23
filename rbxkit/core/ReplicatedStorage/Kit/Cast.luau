--!strict
-- @part cast | the clock of every ability: press, hold, sign, moment, rest, wait; the same rules on server and device | needs
-- No Roblox service is used. `who` can be anything, `now` comes from outside. It says WHEN something happens, never what.
-- Server/Abilities and Client/Abilities use it for you.
--
--	local cast = Cast.new({ ["drop-it"] = card.time })                 -- the block "time" of the ability file
--	cast:press(ana, "drop-it", now)                                     -- true, or false and "busy", "wait", "used", "early"
--	cast:letGo(ana, "drop-it", now)
--	for _, event in cast:step(ana, now) do ... end                      -- { id, name, at, power, tap }: "sign", "go", "over", "ready", "off"
--	cast:stop(ana, "hit", now)                                          -- somebody hit him: an ability that is not out yet is lost
--	cast:renew(ana, "hook-on")                                          -- "once per fall": he stood on the roof again
--
-- sign = the warning starts, everybody may see it.   go = now it counts.   over = it ends.   ready = he may press again.
-- off = nothing came of it (let go too early, stopped). A late step gives all events with their true times, so a slow
-- server decides the same as a fast one. A press up to 0.12 s before he may is remembered and comes by itself: "early".
export type Time = {
	hold: { least: number, most: number, over: string, tap: boolean }?, -- over: "wait" stays, "stop" and "go" let go by themselves
	tell: number, active: number, rest: number, again: number,
	["until"]: string?, -- "let go": the moment lasts while the button is held, at most `active`
	once: string?,
	[string]: any,
}
export type Event = { id: string, name: "sign" | "go" | "over" | "ready" | "off", at: number, power: number, tap: boolean, why: string? }
type Phase = "ready" | "hold" | "tell" | "active" | "rest"
type One = { phase: Phase, id: string?, since: number, let: number?, power: number, tap: boolean, wait: { [string]: number }, used: { [string]: boolean }, early: { id: string, at: number, let: number? }? }
export type Control = {
	press: (self: Control, who: any, id: string, now: number) -> (boolean, string?),
	letGo: (self: Control, who: any, id: string, now: number) -> (),
	step: (self: Control, who: any, now: number) -> { Event },
	stop: (self: Control, who: any, why: string, now: number) -> boolean,
	renew: (self: Control, who: any, id: string) -> (),
	phase: (self: Control, who: any) -> (Phase, string?),
	forget: (self: Control, who: any) -> (),
}

local EARLY = 0.12
local Cast = {}

-- The block "time" of a card with everything in it: what a card leaves out is 0, and a hold waits until he lets go.
function Cast.whole(time: any): Time
	local whole = table.clone(time)
	for _, name in { "tell", "active", "rest", "again" } do
		whole[name] = if time[name] == nil then 0 else time[name]
	end
	if time.hold then
		local least = time.hold.least or 0
		whole.hold = { least = least, most = math.max(least, time.hold.most or least), over = time.hold.over or "wait", tap = time.hold.tap == true }
	end
	return whole
end

-- `slack`: seconds a hold may be too short and still counts. The server gives a little, because a line is never even.
function Cast.new(given: { [string]: any }, slack: number?): Control
	local times: { [string]: Time } = {}
	for id, one in given do
		local time = Cast.whole(one)
		times[id] = time
		for _, name in { "tell", "active", "rest", "again" } do
			local value = time[name]
			if type(value) ~= "number" or not (value >= 0 and value < math.huge) then
				error(`the ability "{id}" has no good time.{name}: seconds, 0 or more`, 2)
			end
		end
	end
	local people: { [any]: One } = {}
	local queue: { [any]: { Event } } = {}
	local self = {} :: Control

	local function get(who: any): One
		local one: One = people[who] or { phase = "ready", id = nil, since = 0, let = nil, power = 0, tap = false, wait = {}, used = {}, early = nil }
		people[who] = one
		queue[who] = queue[who] or {}
		return one
	end
	local function say(who: any, one: One, name: any, at: number, why: string?)
		table.insert(queue[who], { id = one.id :: string, name = name, at = at, power = one.power, tap = one.tap, why = why })
	end
	local function start(who: any, one: One, id: string, now: number, let: number?)
		local time = times[id]
		one.id, one.since, one.let, one.power, one.tap, one.early = id, now, let, 0, false, nil
		if time.hold and time["until"] ~= "let go" then
			one.phase = "hold"
		else
			one.phase = "tell"
			say(who, one, "sign", now)
		end
	end

	-- One step from phase to phase; false when nothing is due yet.
	local function turn(who: any, one: One, now: number): boolean
		local id = one.id
		if not id then
			return false
		end
		local time = times[id]
		if one.phase == "hold" then
			local hold = time.hold :: any
			local let = one.let
			if hold.over ~= "wait" and (not let or let > one.since + hold.most) then
				let = one.since + hold.most -- the arm sinks by itself
			end
			if not let or let > now then
				return false
			end
			local held = let - one.since
			if held < hold.least - (slack or 0) - 1e-9 then
				if not hold.tap then
					say(who, one, "off", let, "too short")
					one.phase, one.since = "rest", let - time.rest
					return true
				end
				one.tap = true
			end
			one.power = if hold.most > hold.least then math.clamp((held - hold.least) / (hold.most - hold.least), 0, 1) else 1
			one.phase, one.since = "tell", let
			say(who, one, "sign", let)
			return true
		elseif one.phase == "tell" then
			local due = one.since + time.tell
			if time["until"] == "let go" and one.let and one.let < due then
				say(who, one, "off", one.let, "let go")
				one.phase, one.since = "rest", one.let - time.rest
				return true
			elseif due > now + 1e-9 then
				return false
			end
			say(who, one, "go", due)
			one.phase, one.since = "active", due
			if time.once then
				one.used[id] = true
			end
			return true
		elseif one.phase == "active" then
			local due = one.since + time.active
			if time["until"] == "let go" and one.let then
				due = math.min(due, math.max(one.since, one.let))
			end
			if due > now + 1e-9 then
				return false
			end
			say(who, one, "over", due)
			one.phase, one.since = "rest", due
			one.wait[id] = due + time.rest + time.again
			return true
		elseif one.phase == "rest" then
			local due = one.since + time.rest
			if due > now + 1e-9 then
				return false
			end
			say(who, one, "ready", math.max(due, one.wait[id] or 0))
			one.phase, one.id, one.since = "ready", nil, due
			return true
		end
		return false
	end
	-- When may he use `id`, as far as the clock knows it now? math.huge while nobody can say.
	local function free(one: One, id: string): number
		local mine = if one.id then times[one.id] else nil
		local ends = one.since
		if one.phase == "rest" and mine then
			ends += mine.rest
		elseif mine and mine["until"] ~= "let go" and (one.phase == "tell" or one.phase == "active") then
			ends += (if one.phase == "tell" then mine.tell else 0) + mine.active + mine.rest + (if one.id == id then mine.again else 0)
		elseif one.phase ~= "ready" then
			return math.huge
		end
		return math.max(ends, one.wait[id] or 0)
	end
	-- Pressed a moment too early: it comes by itself as soon as he may.
	local function wake(who: any, one: One, now: number): boolean
		local early = one.early
		if not early or one.phase ~= "ready" then
			return false
		end
		local due = math.max(one.since, one.wait[early.id] or 0)
		if one.used[early.id] or due - early.at > EARLY + 1e-9 then
			one.early = nil
			return false
		elseif due > now + 1e-9 then
			return false
		end
		start(who, one, early.id, due, if early.let then math.max(due, early.let) else nil)
		return true
	end
	local function run(who: any, now: number): One
		local one = get(who)
		while turn(who, one, now) or wake(who, one, now) do end
		return one
	end

	function self:press(who, id, now)
		if not times[id] then
			error(`there is no ability "{id}"`, 2)
		end
		local one = run(who, now)
		if one.used[id] then
			return false, "used"
		end
		local due = free(one, id)
		if one.phase ~= "ready" or now < due - 1e-9 then
			if due - now <= EARLY then
				one.early = { id = id, at = now, let = nil }
				return false, "early"
			end
			return false, if one.phase == "ready" then "wait" else "busy"
		end
		start(who, one, id, now)
		run(who, now)
		return true, nil
	end
	function self:letGo(who, id, now)
		local one = run(who, now)
		if one.id == id and not one.let then
			one.let = now
			run(who, now)
		elseif one.early and one.early.id == id then
			local time = times[id]
			if time["until"] == "let go" or (time.hold and not time.hold.tap) then
				one.early = nil -- he does not want it any more
			else
				one.early.let = now -- a short tap counts
			end
		end
	end
	function self:step(who, now)
		run(who, now)
		local events = queue[who]
		queue[who] = {}
		return events
	end
	-- True when something was stopped. What is out already stays out, except what one holds.
	function self:stop(who, why, now)
		local one = run(who, now)
		local id = one.id
		if not id or one.phase == "rest" or one.phase == "ready" then
			return false
		end
		local held = times[id]["until"] == "let go"
		if one.phase == "active" and not held then
			return false
		end
		say(who, one, if one.phase == "active" then "over" else "off", now, why)
		one.wait[id] = now + times[id].rest + (if one.phase == "active" then times[id].again else 0)
		one.phase, one.since = "rest", now
		return true
	end
	function self:renew(who, id)
		get(who).used[id] = nil
	end
	function self:phase(who)
		local one = get(who)
		return one.phase, one.id
	end
	function self:forget(who)
		people[who], queue[who] = nil, nil
	end
	return self
end

return Cast

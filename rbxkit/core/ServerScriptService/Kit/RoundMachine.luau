--!strict
-- @part roundmachine | the plan of a round game as pure rules: who may play, what comes next, when it ends; Rounds drives it | needs
-- It knows nothing about Roblox, so a test plays thousands of rounds in a second. It gets the time and who is ready, and
-- gives back what has to be done: vote, load, begin, late, over, clean.
--
--	local machine = RoundMachine.new({ lobby = 20, vote = 12, prepare = 5, play = 180, result = 8, least = 1 })
--	for _, effect in machine:step(now, readyPlayers) do ... end        -- a few times a second
--	machine:loaded(true)     machine:out(player)     machine:finish("goal", { player })
--
-- Every phase has an end, whatever happens. A map that does not load within 30 seconds is given up, the next round comes.
export type Phase = "Waiting" | "Lobby" | "Vote" | "Prepare" | "Playing" | "Result"
export type Rules = {
	lobby: number,
	vote: number?, -- missing: no vote
	prepare: number,
	play: number,
	result: number,
	least: number, -- one is enough for most games
	late: number?, -- so many seconds after the start somebody may still join in
	last: boolean?, -- the round ends when only one is left (if more than one began)
}
export type Effect = { kind: "vote" | "load" | "begin" | "late" | "over" | "clean", member: any }
export type Machine = {
	phase: Phase,
	endsAt: number,
	number: number,
	members: { [any]: boolean }, -- true for people, false for bots
	alive: { [any]: boolean },
	why: string,
	winners: { any },
	step: (self: Machine, now: number, ready: { any }) -> { Effect },
	loaded: (self: Machine, ok: boolean) -> (),
	enter: (self: Machine, bot: any) -> (),
	out: (self: Machine, member: any) -> (), -- fell, was caught, was hit: watches from now on
	gone: (self: Machine, member: any) -> (), -- left the game
	finish: (self: Machine, why: string, winners: { any }?) -> (),
}

local LOADING = 30

local RoundMachine = {}

local function size(set: { [any]: boolean }): number
	local count = 0
	for _ in set do
		count += 1
	end
	return count
end

function RoundMachine.new(rules: Rules): Machine
	local self = {
		phase = "Waiting",
		endsAt = 0,
		number = 0,
		members = {},
		alive = {},
		why = "",
		winners = {},
	} :: Machine
	local ready, givenUpAt, began, many = false, 0, 0, 0
	local ending: { why: string, winners: { any } }? = nil

	local function go(phase: Phase, now: number, length: number)
		self.phase = phase
		self.endsAt = now + length
	end
	local function rest(now: number, count: number)
		go(if count >= rules.least then "Lobby" else "Waiting", now, if count >= rules.least then rules.lobby else 0)
	end

	-- nil while the round goes on, otherwise why it is over and who won.
	local function verdict(now: number): (string?, { any })
		local people, left, someone = 0, 0, nil :: any
		for member, human in self.members do
			people += if human then 1 else 0
		end
		for member in self.alive do
			left += 1
			someone = member
		end
		if ending then
			return ending.why, ending.winners
		elseif people == 0 then
			return "empty", {}
		elseif left == 0 then
			return "nobody", {}
		elseif rules.last and many > 1 and left == 1 then
			return "last", { someone }
		elseif now >= self.endsAt then
			return "time", {}
		end
		return nil, {}
	end

	function self:step(now, present)
		local effects: { Effect } = {}
		local function effect(kind: any, member: any)
			table.insert(effects, { kind = kind, member = member })
		end
		local count = #present
		if self.phase == "Waiting" then
			if count >= rules.least then
				go("Lobby", now, rules.lobby)
			end
		elseif self.phase == "Lobby" or self.phase == "Vote" then
			if count < rules.least then
				go("Waiting", now, 0)
			elseif now >= self.endsAt and self.phase == "Lobby" and (rules.vote or 0) > 0 then
				go("Vote", now, rules.vote :: number)
				effect("vote")
			elseif now >= self.endsAt then
				go("Prepare", now, rules.prepare)
				ready, givenUpAt = false, now + rules.prepare + LOADING
				effect("load")
			end
		elseif self.phase == "Prepare" then
			if count < rules.least or (not ready and now >= givenUpAt) then
				effect("clean")
				rest(now, count)
			elseif ready and now >= self.endsAt then
				self.number += 1
				self.members, self.alive, self.winners, self.why, ending = {}, {}, {}, "", nil
				for _, member in present do
					self.members[member], self.alive[member] = true, true
				end
				began, many = now, count
				go("Playing", now, rules.play)
				effect("begin")
			end
		elseif self.phase == "Playing" then
			if now - began <= (rules.late or 0) then
				for _, member in present do
					if self.members[member] == nil then
						self.members[member], self.alive[member] = true, true
						many += 1
						effect("late", member)
					end
				end
			end
			local why, winners = verdict(now)
			if why then
				self.why, self.winners = why, winners
				go("Result", now, rules.result)
				effect("over")
			end
		elseif now >= self.endsAt then -- Result
			self.members, self.alive = {}, {}
			effect("clean")
			rest(now, count)
		end
		return effects
	end

	-- false: the map is broken, this round is given up at once.
	function self:loaded(ok)
		ready = ok
		if not ok then
			givenUpAt = 0
		end
	end

	-- A bot takes part. Bots count for "the last one", but a round without people ends.
	function self:enter(bot)
		if self.phase == "Playing" then
			self.members[bot], self.alive[bot] = false, true
			many = size(self.members)
		end
	end

	function self:out(member)
		self.alive[member] = nil
	end

	function self:gone(member)
		self.members[member], self.alive[member] = nil, nil
	end

	function self:finish(why, winners)
		if self.phase == "Playing" and not ending then
			ending = { why = why, winners = winners or {} }
		end
	end
	return self
end

return RoundMachine

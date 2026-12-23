--!strict
-- @part brain | what an enemy wants next: rest, notice, chase, swing, strike, go home; pure rules, Crowd moves the bodies | needs
-- No Roblox service is used. `see` is what it knows right now; the answer is the new state, the target and when to think again.
--
--	local kind = { speed = 10, sight = 60, angle = 200, react = 0.5, reach = 5, windup = 0.5, every = 1.2, leash = 120 }
--	Brain.think(mind, kind, { target = ana, far = 32, sees = true, fromHome = 10 }, now)       -- mind.state is "notice" now
--
--	rest -> notice (it has seen somebody and needs a moment, so nobody is attacked out of nothing) -> chase -> swing (the
--	arm goes up: time to step back) -> strike (now it hurts) -> chase ...    too far from home or nobody left -> home -> rest
--
-- The windup is what makes a fight fair: a blow that cannot be seen coming feels like a mistake of the game.
export type State = "rest" | "walk" | "notice" | "chase" | "swing" | "strike" | "home" | "down"
export type Kind = {
	speed: number, -- studs a second while chasing; a player walks 16 to 18
	sight: number, -- studs
	angle: number?, -- degrees it sees in front of it, 360 when missing
	react: number?, -- seconds between seeing and chasing
	reach: number, -- studs of its blow
	windup: number?, -- seconds the blow can be seen coming
	every: number, -- seconds between two blows
	leash: number?, -- studs from home until it gives up
	stroll: number?, -- studs it walks around its home while nobody is there
}
export type Mind = { state: State, target: any, since: number, struck: number, lost: number }
export type See = {
	target: any, -- the nearest one it may attack, or nil
	far: number, -- studs to it, from the kind of the place where both stand
	sees: boolean, -- inside the angle and no wall between
	fromHome: number,
}

local Brain = {}

local FORGET = 5 -- seconds it still follows somebody it does not see any more

function Brain.new(now: number): Mind
	return { state = "rest", target = nil, since = now, struck = -math.huge, lost = now }
end

local function go(mind: Mind, state: State, now: number)
	if mind.state ~= state then
		mind.state, mind.since = state, now
	end
end

-- Returns the seconds until it wants to think again: soon in a fight, rarely when nobody is there.
function Brain.think(mind: Mind, kind: Kind, see: See, now: number): number
	local state = mind.state
	if state == "down" then
		return math.huge
	elseif state == "swing" then
		local left = mind.since + (kind.windup or 0.4) - now
		if left > 0.001 then
			return left
		end
		go(mind, "strike", now) -- whoever still stands in reach is hit now; Crowd asks that once
		mind.struck = now
		return 0.15
	elseif state == "strike" then
		go(mind, "chase", now)
	end
	if see.sees then
		mind.lost = now
	end
	local tooFar = see.fromHome > (kind.leash or math.huge)
	if see.target == nil or tooFar or now - mind.lost > FORGET then
		mind.target = nil
		if mind.state ~= "rest" and mind.state ~= "walk" then
			go(mind, if see.fromHome > 4 then "home" else "rest", now)
		end
		if tooFar or see.target == nil or not see.sees then
			return if mind.state == "home" then 0.3 else 0.8
		end
	end
	if mind.state == "home" and see.fromHome > (kind.leash or math.huge) * 0.5 then
		return 0.3 -- first back, or it would run to and fro at the end of its leash
	elseif mind.state == "rest" or mind.state == "walk" or mind.state == "home" then
		if see.sees and see.far <= kind.sight then
			mind.target = see.target
			go(mind, "notice", now)
			return kind.react or 0.4
		end
		return if see.far < kind.sight * 1.5 then 0.35 else 1
	elseif mind.state == "notice" then
		if now - mind.since >= (kind.react or 0.4) - 0.001 then
			go(mind, "chase", now)
		else
			return mind.since + (kind.react or 0.4) - now
		end
	end
	mind.target = see.target
	if see.far <= kind.reach and see.sees and now - mind.struck >= kind.every - (kind.windup or 0.4) then
		go(mind, "swing", now)
		return kind.windup or 0.4
	end
	return if see.far < kind.reach * 3 then 0.1 else 0.3
end

return Brain

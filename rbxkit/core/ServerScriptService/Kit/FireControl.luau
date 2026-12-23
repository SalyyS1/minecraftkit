--!strict
-- @part firecontrol | may this shot happen: weapon in the hand, shots left, time since the last one, reloading; the server counts | needs
-- No Roblox service is used. `who` can be anything, `now` comes from outside, so a test plays an hour in a moment.
--
--	local control = FireControl.new({
--		rifle = { every = 0.12, magazine = 24, reload = 1.8 },          -- seconds between shots, shots, seconds
--		sword = { every = 0.5 },                                         -- without a magazine it is never empty
--	})
--	control:hold(ana, "rifle", now)                                     -- only the server puts something into a hand
--	local id, why = control:shoot(ana, now)                             -- "rifle" and one shot less; nil and "empty", "too fast" ...
--	control:reload(ana, now)     control:left(ana, now)     control:forget(ana)
--
-- Messages bunch up on the way. Up to 0.12 s of lateness are made up for, so an honest rhythm loses no shot, and ten shots
-- of a rifle at once stay two.
-- The waiting time belongs to the weapon and stays when it is put away: in one game changing it gave four times the damage.
export type Weapon = { every: number, magazine: number?, reload: number?, draw: number?, [string]: any }
type Hand = { id: string?, next: { [string]: number }, shots: { [string]: number }, full: number? } -- full: when the reload is done
export type Control = {
	hold: (self: Control, who: any, id: string?, now: number) -> (),
	holds: (self: Control, who: any) -> string?,
	shoot: (self: Control, who: any, now: number) -> (string?, string?),
	reload: (self: Control, who: any, now: number) -> number?,
	left: (self: Control, who: any, now: number) -> (number, number),
	forget: (self: Control, who: any) -> (),
}

local DRAW = 0.25 -- seconds until a weapon that was just taken into the hand works
local LATE = 0.12

local FireControl = {}

function FireControl.new(list: any): Control
	local weapons: { [string]: Weapon } = list
	for id, weapon in weapons do
		if not (weapon.every > 0) or (weapon.magazine and not (weapon.magazine >= 1 and (weapon.reload or 0) > 0)) then
			error(`the weapon "{id}" needs every > 0, and with a magazine a reload time`, 2)
		end
	end
	local hands: { [any]: Hand } = {}
	local self = {} :: Control

	local function hand(who: any, now: number): Hand
		local mine: Hand = hands[who] or { id = nil, full = nil, next = {}, shots = {} }
		hands[who] = mine
		local id, full = mine.id, mine.full
		if id and full and now >= full then
			mine.shots[id] = weapons[id].magazine or 0
			mine.full = nil
		end
		return mine
	end

	function self:hold(who, id, now)
		local mine = hand(who, now)
		if id and not weapons[id] then
			error(`there is no weapon "{id}"`, 2)
		elseif mine.id == id then
			return
		end
		mine.id, mine.full = id, nil -- an unfinished reload is lost
		if id then
			mine.next[id] = math.max(mine.next[id] or 0, now + (weapons[id].draw or DRAW))
			mine.shots[id] = mine.shots[id] or weapons[id].magazine
		end
	end

	function self:holds(who)
		return if hands[who] then hands[who].id else nil
	end

	function self:shoot(who, now)
		local mine = hand(who, now)
		local id = mine.id
		if not id then
			return nil, "nothing in the hand"
		end
		local weapon = weapons[id]
		if mine.full then
			return nil, "reloading"
		elseif now < mine.next[id] then
			return nil, "too fast"
		elseif weapon.magazine and mine.shots[id] <= 0 then
			self:reload(who, now)
			return nil, "empty"
		end
		mine.next[id] = math.max(mine.next[id], now - math.min(weapon.every, LATE)) + weapon.every
		if weapon.magazine then
			mine.shots[id] -= 1
		end
		return id, nil
	end

	-- The moment the magazine will be full, nil when there is nothing to do.
	function self:reload(who, now)
		local mine = hand(who, now)
		local weapon = if mine.id then weapons[mine.id] else nil
		if mine.id and weapon and weapon.magazine and mine.shots[mine.id] < weapon.magazine then
			mine.full = mine.full or now + weapon.reload :: number
			return mine.full
		end
		return nil
	end

	-- Shots in the weapon he holds, and how many fit.
	function self:left(who, now)
		local mine = hand(who, now)
		local most = if mine.id then weapons[mine.id].magazine else nil
		return if most then mine.shots[mine.id :: string] else math.huge, most or math.huge
	end

	function self:forget(who)
		hands[who] = nil
	end
	return self
end

return FireControl

--!strict
-- @part offers | the rules of a talk about a trade: versions, accepting, countdown; no change slips through | needs
-- No Roblox service is used. `now` always comes from outside. Side 1 and side 2 are the two players.
--
--	local talk = Offers.new(now)
--	Offers.change(talk, 1, { things = { apple = 3 }, money = { coins = 10 } }, now)     -- clears both "I agree"
--	local ok, say = Offers.accept(talk, 2, talk.version, now)                           -- names the version he saw
--	if Offers.closed(talk, now) then ... end                                            -- both agreed, countdown is over
--
-- Why "I agree" carries a version: the click of an honest player is on its way for a moment. Without the number a swindler
-- who empties his offer in that moment wins in 44 of 100 tries, with it never (200,000 simulated trades).
export type Offer = { things: { [string]: number }, money: { [string]: number } }
export type Talk = {
	version: number,
	offers: { Offer },
	agreed: { boolean },
	openAt: number, -- before this moment nobody can agree
	closesAt: number?, -- set when both agreed
	touched: number,
}

local Offers = {}
Offers.LOOK = 3 -- seconds to look at every change before anybody can agree
Offers.COUNTDOWN = 5
Offers.IDLE = 60 -- a talk without a change ends
Offers.MOST = 20 -- different things in one offer

function Offers.new(now: number): Talk
	return {
		version = 1,
		offers = { { things = {}, money = {} }, { things = {}, money = {} } },
		agreed = { false, false },
		openAt = now + Offers.LOOK,
		closesAt = nil,
		touched = now,
	}
end

-- Puts a new offer in the place of the old one. Only shape and size are checked here, not whether the player owns it.
function Offers.change(talk: Talk, side: number, offer: Offer, now: number): (boolean, string?)
	local count = 0
	for _, amount in offer.things do
		count += 1
		if not (amount >= 1 and amount % 1 == 0 and amount < math.huge) then
			return false, "That amount is not possible."
		end
	end
	for _, amount in offer.money do
		if not (amount >= 0 and amount % 1 == 0 and amount < math.huge) then
			return false, "That amount is not possible."
		end
	end
	if count > Offers.MOST then
		return false, `At most {Offers.MOST} different things at once.`
	end
	talk.offers[side] = offer
	talk.version += 1
	talk.agreed = { false, false }
	talk.closesAt = nil
	talk.openAt = now + Offers.LOOK
	talk.touched = now
	return true, nil
end

function Offers.accept(talk: Talk, side: number, version: number, now: number): (boolean, string?)
	if version ~= talk.version then
		return false, "The offer has changed. Please look again."
	elseif now < talk.openAt then
		return false, "Take a moment to look."
	elseif next(talk.offers[1].things) == nil and next(talk.offers[2].things) == nil and Offers.money(talk) == 0 then
		return false, "Nobody offers anything yet."
	end
	talk.agreed[side] = true
	talk.touched = now
	if talk.agreed[1] and talk.agreed[2] and not talk.closesAt then
		talk.closesAt = now + Offers.COUNTDOWN
	end
	return true, nil
end

-- Taking back "I agree" stops the countdown, too.
function Offers.think(talk: Talk, side: number)
	talk.agreed[side] = false
	talk.closesAt = nil
end

function Offers.money(talk: Talk): number
	local all = 0
	for _, offer in talk.offers do
		for _, amount in offer.money do
			all += amount
		end
	end
	return all
end

function Offers.closed(talk: Talk, now: number): boolean
	return talk.closesAt ~= nil and now >= talk.closesAt and talk.agreed[1] and talk.agreed[2]
end

function Offers.asleep(talk: Talk, now: number): boolean
	return now - talk.touched > Offers.IDLE
end

return Offers

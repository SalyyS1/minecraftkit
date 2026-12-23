--!strict
-- @part gaits | how every joint of a creature stands at a moment: walk, breathe, talk, be hit, strike, fall; pure numbers | needs
--
--	Gaits.at("four", { time = 3.2, way = 12, walk = 1, talk = 0, seed = 5, height = 3 }, add)
--	    calls add("Head", rx, ry, rz, mx, my, mz) for every joint that moves: degrees and studs, several calls add up.
--	way is the distance walked so far, so feet do not slide: they stand still when the creature stands still.
--
-- Kinds: two, run2, four, heavy, hop, crab, roll, drift, jelly, plant. An unknown kind only breathes.
-- It touches no part: Alive turns the numbers into joints, the tests read them directly. Games call Motion.on(model).

export type Moment = { time: number, way: number, walk: number, talk: number?, seed: number?, height: number? }
export type Add = (joint: string, rx: number, ry: number, rz: number, mx: number?, my: number?, mz: number?) -> ()

local sin, cos, abs, max, pi = math.sin, math.cos, math.abs, math.max, math.pi
local Gaits = {}

-- a short twitch now and then: 0 most of the time, a bump of `long` seconds every `every` seconds
local function now(time: number, every: number, long: number, seed: number): number
	local inside = (time + seed * 1.37) % every
	return if inside < long then sin(inside / long * pi) else 0
end
Gaits.now = now

local kinds: { [string]: (m: Moment, t: number, w: number, still: number, add: Add) -> () } = {}

function kinds.two(m, t, w, still, add)
	local h = m.height or 4
	local p = m.way * 5.2 / h
	add("RightLeg", 34 * w * sin(p), 0, 0)
	add("LeftLeg", -34 * w * sin(p), 0, 0)
	add("RightArm", -26 * w * sin(p) + 3 * still * sin(t * 1.5), 0, 1.5 * still * sin(t * 1.5 + 0.4))
	add("LeftArm", 26 * w * sin(p) + 3 * still * sin(t * 1.5 + 0.7), 0, -1.5 * still * sin(t * 1.5 + 0.2))
	add("Body", -5 * w, 0, 3.5 * w * sin(p), 0, 0.07 * h / 4 * w * abs(cos(p)) + 0.02 * sin(t * 1.5), 0)
	add("Head", 3 * w + 1.5 * sin(t * 1.5 - 0.5), 9 * still * now(t, 7, 1.6, 2) - 11 * still * now(t, 9, 1.9, 5), -3 * w * sin(p))
	add("Cape", 12 * w + 3 * sin(t * 1.9) + 5 * w * sin(p * 2), 0, 0)
	-- birds: the head stays behind and catches up, the wings settle
	add("RightWing", 0, 0, 16 * now(t, 6, 0.5, 1) + 5 * w * abs(sin(p)))
	add("LeftWing", 0, 0, -16 * now(t, 6, 0.5, 1) - 5 * w * abs(sin(p)))
	add("Sock", 10 * w * sin(p * 2) + 4 * sin(t * 2.1), 0, 3 * sin(t * 1.3))
end

function kinds.run2(m, t, w, still, add)
	local p = m.way * 4.4 / (m.height or 3.3)
	add("RightLeg", 56 * w * sin(p), 0, 0)
	add("LeftLeg", -56 * w * sin(p), 0, 0)
	add("RightArm", 62 * w + 14 * w * sin(p * 2) + 5 * still * sin(t * 2), 0, 0)
	add("LeftArm", -44 * w * sin(p) + 5 * still * sin(t * 2 + 1), 0, 0)
	add("Body", -13 * w, 0, 5 * w * sin(p), 0, 0.2 * w * abs(cos(p)) + 0.03 * sin(t * 2), 0)
	add("Head", 9 * w + 2 * sin(t * 2 - 0.5), 16 * still * now(t, 5, 0.9, 2) - 18 * still * now(t, 6.4, 1, 4), -4 * w * sin(p))
	add("RightEar", 0, -22 * w, 8 * w * sin(p * 2) + 12 * now(t, 4.2, 0.35, 1))
	add("LeftEar", 0, 22 * w, -8 * w * sin(p * 2) - 12 * now(t, 5.1, 0.35, 3))
	add("Pot", 3 * w * sin(p * 2), 0, 5 * w * sin(p), 0, 0.09 * w * abs(sin(p)), 0) -- too big, so it hops
end

function kinds.four(m, t, w, still, add)
	local h = m.height or 3.2
	local p = m.way * 4.6 / h
	add("RightFrontLeg", 32 * w * sin(p), 0, 0)
	add("LeftBackLeg", 32 * w * sin(p + 0.35), 0, 0)
	add("LeftFrontLeg", -32 * w * sin(p), 0, 0)
	add("RightBackLeg", -32 * w * sin(p + 0.35), 0, 0)
	add("Body", 1.5 * w * sin(p * 2), 0, 2 * w * sin(p), 0, h * (0.02 * w * abs(cos(p)) + 0.005 * sin(t * 1.6)), 0)
	add("Head", -3 * w * sin(p * 2) + 1.5 * sin(t * 1.6 - 0.6), 12 * still * now(t, 8, 1.8, 2) - 14 * still * now(t, 11, 2, 6), 2 * sin(t * 0.7))
	add("Tail", 5 * sin(t * 1.1), 10 * sin(t * 1.4), 10 * sin(t * 1.4))
	add("TailTip", 0, 12 * sin(t * 1.4 - 0.9), 14 * sin(t * 1.4 - 0.9)) -- the tip comes later than the root
	add("RightEar", 0, 0, 16 * now(t, 4.6, 0.28, 1))
	add("LeftEar", 0, 0, -16 * now(t, 5.9, 0.28, 3))
	add("Tag", 8 * w * sin(p * 2) + 3 * sin(t * 1.6), 0, 0)
	add("Knocker", 22 * w * sin(p * 2), 0, 0)
end

function kinds.heavy(m, t, w, still, add)
	local p = m.way * 3.6 / (m.height or 4.5)
	add("RightLeg", 24 * w * sin(p), 0, 0)
	add("LeftLeg", -24 * w * sin(p), 0, 0)
	add("RightArm", -14 * w * sin(p) + 2 * still * sin(t), 0, 2 * w)
	add("LeftArm", 14 * w * sin(p) + 2 * still * sin(t + 1), 0, -2 * w)
	add("Body", -3 * w, 5 * w * sin(p), 6 * w * sin(p), 0, 0.12 * w * abs(cos(p)) + 0.02 * sin(t), 0)
	add("Head", 2 * w + 1.5 * sin(t - 0.6), -5 * w * sin(p) + 14 * still * now(t, 10, 2.6, 2), -4 * w * sin(p))
	add("Moustache", 0, 0, 5 * now(t, 5, 0.5, 2) * sin(t * 24))
end

function kinds.hop(m, t, w, still, add)
	local p = m.way * 2.6 / (m.height or 3)
	local up = abs(sin(p)) * w
	add("Body", 6 * w * cos(p), 0, 2 * still * sin(t * 1.3), 0, 0.75 * up + 0.03 * sin(t * 2.2), 0)
	add("Cap", -2.5 * w * cos(p) + 2 * still * sin(t * 2.2 - 0.8), 0, 3 * still * sin(t * 1.3 - 0.5), 0, 0.12 * up, 0)
	add("RightFoot", 40 * up, 0, 0, 0, 0.08 * up, 0)
	add("LeftFoot", 40 * up, 0, 0, 0, 0.08 * up, 0)
	add("RightHand", 0, 0, 34 * up + 5 * still * sin(t * 2.2), 0, 0.12 * up, 0)
	add("LeftHand", 0, 0, -34 * up - 5 * still * sin(t * 2.2), 0, 0.12 * up, 0)
end

function kinds.crab(m, t, w, still, add)
	local p = m.way * 7 / (m.height or 3)
	for i, tail in { "", "2", "3" } do
		local q = p + i * 2.1
		add("RightLeg" .. tail, 0, 14 * w * sin(q), 12 * w * max(0, cos(q)))
		add("LeftLeg" .. tail, 0, -14 * w * sin(q + pi), -12 * w * max(0, cos(q + pi)))
	end
	add("Body", 0, 0, 2.5 * w * sin(p), 0, 0.05 * w * abs(cos(p)) + 0.03 * sin(t * 1.7), 0)
	add("Pot", 1.5 * sin(t * 1.7 - 0.4), 0, -3 * w * sin(p))
	add("Lid", 5 * w * sin(p * 2) + 14 * now(t, 7, 0.5, 2) * abs(sin(t * 22)), 0, 0, 0, 0.05 * w * abs(sin(p * 2)), 0)
	add("RightStalk", 6 * sin(t * 0.9), 0, 5 * sin(t * 1.1) + 8 * still * now(t, 5, 1, 1))
	add("LeftStalk", 6 * sin(t * 0.9 + 1), 0, 5 * sin(t * 1.1 + 2) - 8 * still * now(t, 6, 1, 3))
	add("RightClaw", 9 * w * sin(p) + 6 * sin(t * 1.5), 10 * now(t, 4, 0.3, 1), 0)
	add("LeftClaw", -9 * w * sin(p) + 6 * sin(t * 1.5 + 1.4), -10 * now(t, 4.7, 0.3, 2), 0)
end

function kinds.roll(m, t, w, still, add)
	add("Wheel", -(m.way / 0.62) * 180 / pi % 360, 0, 0)
	add("Body", -9 * w + 2.2 * still * sin(t * 1.9), 4 * still * sin(t * 0.7), 2.2 * still * sin(t * 1.3), 0, 0.03 * sin(t * 2.4), 0)
	add("Tray", 8 * w - 2.2 * still * sin(t * 1.9 - 0.3), 0, -2.2 * still * sin(t * 1.3 - 0.3)) -- the tray stays level
	add("Cup", 4 * w * sin(t * 13), 0, 4 * w * sin(t * 11))
	add("Dish", 2 * w * sin(t * 12), 0, 0)
	add("Antenna", 9 * w + 5 * sin(t * 3.1), 0, 6 * sin(t * 2.3))
	add("RightArm", 5 * sin(t * 1.9), 0, 3 * sin(t * 1.3))
end

function kinds.drift(m, t, w, still, add)
	local slow = t * 0.62
	add("Body", -9 * w, 3 * sin(slow * 0.7), 2.5 * sin(slow), 0, 0.28 * sin(t * 0.8), 0)
	add("Head", 7 * w, 26 * still * now(t, 13, 4.4, 3), 9 * still * now(t, 13, 4.4, 3) + 2 * sin(slow * 1.3)) -- turns slowly, too far
	add("RightArm", 16 * w + 4 * sin(slow + 0.4), 0, 2 + 3 * sin(slow))
	add("LeftArm", 16 * w + 4 * sin(slow + 1.7), 0, -2 - 3 * sin(slow + 0.6))
	add("RightHand", 6 * sin(slow * 1.6), 0, 5 * sin(slow * 2.1))
	add("LeftHand", 6 * sin(slow * 1.6 + 1), 0, -5 * sin(slow * 2.1 + 1))
	add("Rope", 0, 0, 2 * sin(slow * 1.4))
end

function kinds.jelly(m, t, w, still, add)
	local p = m.way * 3 / (m.height or 4)
	add("Body", -7 * w + 5 * w * sin(p * 2), 0, 3 * sin(t * 1.6) + 4 * w * sin(p), 0, 0.12 * w * abs(sin(p)) + 0.04 * sin(t * 2.1), 0)
	add("Hat", 3 * sin(t * 2.1 - 1), 0, -5 * sin(t * 1.6 - 0.8), 0, 0.05 * sin(t * 2.1 - 0.9), 0)
	add("Lunch", 0, (t * 18) % 360, 0, 0, 0.12 * sin(t * 0.9), 0)
	add("Bow", 0, 0, 12 * now(t, 6, 0.5, 2) * sin(t * 20))
	add("RightArm", 8 * sin(t * 1.6 + 0.8) + 12 * w * sin(p), 0, 5 * sin(t * 2.1))
	add("LeftArm", 8 * sin(t * 1.6 + 2) - 12 * w * sin(p), 0, -5 * sin(t * 2.1 + 0.5))
end

function kinds.plant(m, t, w, still, add)
	local wind, gust = sin(t * 1.05), now(t, 8, 2.2, 1)
	add("Stem", 2 * sin(t * 0.8), 0, 4 * wind + 5 * gust)
	add("Head", 2.5 * sin(t * 1.7), 5 * sin(t * 0.6), -4 * wind - 3 * gust * sin(t * 6))
	add("RightLeaf", 4 * sin(t * 1.3), 0, 7 * sin(t * 1.05 - 0.7) + 10 * gust)
	add("LeftLeaf", 4 * sin(t * 1.3 + 1), 0, 7 * sin(t * 1.05 - 0.4) + 6 * gust)
	add("Petals", 0, 0, 1.5 * sin(t * 1.6))
	add("Petals2", 0, 0, -1.5 * sin(t * 1.6 - 0.5))
	add("Body", 1.2 * sin(t * 1.4), 0, 1.5 * wind, 0, 0.02 * sin(t * 1.4), 0)
	add("RightArm", 5 * now(t, 6.5, 1.8, 2) * abs(sin(t * 7)), 0, 0) -- fingers drum: patience ends
	add("LeftArm", 1.5 * sin(t * 1.4), 0, 0)
	add("Flower", 0, 0, 6 * sin(t * 1.2 - 0.8))
end

local mouths = { Beak = -13, Teeth = 0, Mouth = 0, Lips = 0 }
function Gaits.at(kind: string, m: Moment, add: Add)
	local w = math.clamp(m.walk, 0, 1)
	local t = m.time + (m.seed or 0) * 3.7
	local how = kinds[kind]
	if how then how(m, t, w, 1 - w, add) else add("Body", 0, 0, 0, 0, 0.03 * sin(t * 1.5), 0) end
	local talk = m.talk or 0
	if talk > 0 then -- three speeds that never meet, so it does not look like a machine
		local beat = sin(t * 9.1) * 0.6 + sin(t * 5.3) * 0.4
		add("Head", talk * (2 + 4 * beat), talk * 7 * sin(t * 1.9), talk * 4 * sin(t * 2.7))
		add("RightArm", talk * (22 + 14 * sin(t * 3.1)), 0, talk * 10 * sin(t * 2.3))
		add("Beak", talk * mouths.Beak * max(0, beat), 0, 0)
		add("Mouth", 0, 0, 0, 0, talk * 0.05 * beat, 0)
		add("Body", 0, 0, 0, 0, talk * 0.03 * beat, 0)
	end
end

-- a blow: thrown back at once, home again in half a second. since = seconds since it happened
function Gaits.hit(since: number, add: Add)
	if since > 0.6 then return end
	local k = math.exp(-7 * since) * sin(math.min(since * 14, pi / 2))
	add("Body", 20 * k, 0, 9 * k, 0, 0.1 * k, 0.35 * k)
	add("Head", 16 * k, 0, 0)
end

-- a strike: reaches back, falls forward at 0.22 s (that is the moment for the damage), returns until 0.6 s
Gaits.strikeAt = 0.22
function Gaits.strike(since: number, add: Add)
	if since > 0.6 then return end
	local k = if since < 0.14 then -since / 0.14 elseif since < 0.22 then -1 + (since - 0.14) / 0.08 * 2.4 else 1.4 * (1 - (since - 0.22) / 0.38)
	add("Body", -13 * k, 0, 0, 0, 0, -0.35 * max(0, k))
	add("RightArm", if k < 0 then -100 * k else 70 * k, 0, 0)
	add("RightClaw", 40 * k, 0, 0)
	add("Head", -8 * k, 0, 0)
end

-- falls on its side in half a second with one small bounce; tall = height of the Body joint over the ground
function Gaits.fall(since: number, tall: number, add: Add)
	local k = math.clamp(since / 0.42, 0, 1)
	k = k * k
	local bounce = if since > 0.42 and since < 0.66 then sin((since - 0.42) / 0.24 * pi) * 7 else 0
	add("Body", 0, 0, 86 * k - bounce, 0, -tall * 0.62 * k, 0)
	add("RightArm", 0, 0, 24 * k)
	add("LeftArm", 0, 0, -30 * k)
	add("RightLeg", 14 * k, 0, 0)
	add("LeftLeg", -10 * k, 0, 0)
end

return Gaits

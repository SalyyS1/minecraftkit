--!nonstrict
-- The clock of abilities, who stands inside a shape, and states with an end: eight abilities of eight kinds, held, tapped, hammered.
local Lab = require("./lab")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame
local KIT = "@game/ReplicatedStorage/Kit/"

local TIMES = {
	["door-first"] = { tell = 0.9, active = 4, rest = 1.6, again = 5 },
	["drop-it"] = { hold = { least = 0.35, most = 0.7, over = "wait", tap = true }, tell = 0.15, active = 0.1, rest = 0.4, again = 0 },
	["hook-on"] = { hold = { least = 0, most = 2.5, over = "stop", tap = false }, tell = 0, active = 2.5, ["until"] = "let go", rest = 0.5, again = 0, once = "per fall" },
	["listen-in"] = { hold = { least = 2.5, most = 2.5, over = "go", tap = false }, tell = 0, active = 0.5, rest = 0.3, again = 0, once = "per stage" },
	["open-the-shutter"] = { hold = { least = 0.4, most = 3, over = "wait", tap = false }, tell = 0.1, active = 0.6, rest = 3, again = 0 },
	["rope-home"] = { hold = { least = 0.3, most = 12, over = "stop", tap = false }, tell = 0.3, active = 12, ["until"] = "let go", rest = 1, again = 0, once = "per tide" },
	["slide-it"] = { hold = { least = 0.2, most = 1.4, over = "wait", tap = true }, tell = 0, active = 1.83, rest = 0.3, again = 0 },
	["snap-open"] = { hold = { least = 0, most = 4, over = "stop", tap = false }, tell = 0, active = 4, ["until"] = "let go", rest = 0.6, again = 0 },
}

local function names(events): string
	local list = {}
	for _, event in events do
		table.insert(list, `{event.name}@{string.format("%.2f", event.at)}`)
	end
	return table.concat(list, " ")
end

Lab.suite("cast", function(check, planted)
	local s = Lab.world():server()
	local Cast, Shapes, States = s.require(KIT .. "Cast"), s.require(KIT .. "Shapes"), s.require(KIT .. "States")
	local AbilityCard = s.require(KIT .. "AbilityCard")

	for id, time in TIMES do
		-- once, as a player would: hold as long as it needs, then wait
		local cast = Cast.new(TIMES)
		local let = if time["until"] then time.tell + 0.5 elseif time.hold then math.max(time.hold.least, 0.2) else 0.1
		cast:press("ana", id, 0)
		cast:letGo("ana", id, let)
		local events, first = cast:step("ana", 60), {}
		local seen = names(events)
		for _, event in events do
			first[event.name] = first[event.name] or event.at
		end
		check(`{id} comes and ends: {seen}`, first.sign and first.go and first.over and first.ready)
		check(`{id}: the sign comes before the moment`, first.go and math.abs(first.go - first.sign - time.tell) < 1e-6)
		check(`{id}: the wait is kept`, first.ready and math.abs(first.ready - first.over - time.rest - time.again) < 1e-6)

		-- the same in small steps
		local slow, list, down = Cast.new(TIMES), {}, true
		slow:press("ana", id, 0)
		for step = 1, 400 do
			local now = step * 0.05
			if down and now >= let then
				slow:letGo("ana", id, let)
				down = false
			end
			for _, event in slow:step("ana", now) do
				table.insert(list, event)
			end
		end
		check(`{id}: a slow server decides the same`, names(list) == seen)

		-- thirty times a second for a minute
		local wild, count = Cast.new(TIMES), 0
		for step = 0, 30 * (if planted then 20 else 60) do
			local now = step / 30
			if step % 2 == 0 then
				wild:press("bo", id, now)
			else
				wild:letGo("bo", id, now)
			end
			if step % 90 == 0 then
				wild:renew("bo", id)
			end
			for _, event in wild:step("bo", now) do
				count += if event.name == "go" then 1 else 0
			end
		end
		local most = (if planted then 20 else 60) / math.max(time.tell + time.rest + time.again, 0.03) + 1
		check(`{id}: hammering gives no more than the clock allows ({count} of {math.floor(most)})`, count <= most)
	end

	local cast = Cast.new(TIMES)
	cast:press("ana", "drop-it", 0) cast:letGo("ana", "drop-it", 0.1)
	local go = cast:step("ana", 5)
	check("a tap is the gentle one", go[2] and go[2].name == "go" and go[2].tap)
	cast = Cast.new(TIMES)
	cast:press("ana", "drop-it", 0) cast:letGo("ana", "drop-it", 0.32)
	local strict = cast:step("ana", 5)[2].tap
	cast = Cast.new(TIMES, 0.06)
	cast:press("ana", "drop-it", 0) cast:letGo("ana", "drop-it", 0.32)
	check("the server forgives 0.06 s of a shaky line", strict and not cast:step("ana", 5)[2].tap)
	cast = Cast.new(TIMES)
	cast:press("ana", "open-the-shutter", 0) cast:letGo("ana", "open-the-shutter", 0.2)
	check("let go too early: nothing", names(cast:step("ana", 5)) == "off@0.20 ready@0.20")
	cast = Cast.new(TIMES)
	cast:press("ana", "listen-in", 0) cast:letGo("ana", "listen-in", 2.4)
	check("broken off a moment before the end: nothing", string.find(names(cast:step("ana", 5)), "go@", 1, true) == nil)
	cast = Cast.new(TIMES)
	cast:press("ana", "listen-in", 0)
	check("held to the end it comes by itself", string.find(names(cast:step("ana", 9)), "go@2.50", 1, true) ~= nil)
	check("once is once", select(2, cast:press("ana", "listen-in", 10)) == "used")
	cast:renew("ana", "listen-in")
	check("until it is new again", (cast:press("ana", "listen-in", 11)))
	cast = Cast.new(TIMES)
	cast:press("ana", "slide-it", 0) cast:letGo("ana", "slide-it", 0.8)
	check("half the holding is half the power", math.abs(cast:step("ana", 1)[1].power - 0.5) < 1e-6)
	cast = Cast.new(TIMES)
	cast:press("ram", "door-first", 0)
	check("a hit during the sign breaks it off", cast:stop("ram", "slam", 0.5) and names(cast:step("ram", 9)) == "sign@0.00 off@0.50 ready@2.10")
	cast = Cast.new(TIMES)
	cast:press("ram", "door-first", 0)
	check("a hit after the moment does not", not cast:stop("ram", "slam", 1.5) and string.find(names(cast:step("ram", 20)), "over@4.90", 1, true) ~= nil)

	-- a moment too early
	cast = Cast.new(TIMES)
	cast:press("ana", "snap-open", 0) cast:letGo("ana", "snap-open", 1)
	check("0.1 s too early counts and says so", select(2, cast:press("ana", "snap-open", 1.5)) == "early" and string.find(names(cast:step("ana", 1.7)), "go@1.60", 1, true) ~= nil)
	cast = Cast.new(TIMES)
	cast:press("ana", "snap-open", 0) cast:letGo("ana", "snap-open", 1)
	check("0.4 s too early does not", select(2, cast:press("ana", "snap-open", 1.2)) == "busy" and string.find(names(cast:step("ana", 5)), "go@1.60", 1, true) == nil)
	cast = Cast.new({ plain = { tell = 0, active = 0, rest = 0.2, again = 1 } })
	cast:press("ana", "plain", 0) cast:step("ana", 1)
	check("also at the end of a wait", select(2, cast:press("ana", "plain", 1)) == "wait" and select(2, cast:press("ana", "plain", 1.1)) == "early")
	cast:letGo("ana", "plain", 1.15)
	check("and a short tap is enough", string.find(names(cast:step("ana", 2)), "sign@1.20 go@1.20", 1, true) ~= nil)
	cast = Cast.new(TIMES)
	cast:press("ana", "snap-open", 0) cast:letGo("ana", "snap-open", 1) cast:press("ana", "snap-open", 1.5) cast:letGo("ana", "snap-open", 1.55)
	check("what is held and let go before it began does not come", string.find(names(cast:step("ana", 5)), "go@1.60", 1, true) == nil)
	check("a card without good times is refused", not pcall(Cast.new, { bad = { tell = 0 / 0, active = 0, rest = 0, again = 0 } }) and not pcall(Cast.new, { bad = { tell = -1 } }))
	cast = Cast.new({ short = { hold = { least = 0.35 }, tell = 0.15, active = 0.1, rest = 0.4 }, tiny = {} })
	cast:press("ana", "short", 0) cast:letGo("ana", "short", 0.5)
	check("what a card leaves out counts as nothing", names(cast:step("ana", 5)) == "sign@0.50 go@0.65 over@0.75 ready@1.15" and cast:press("ana", "tiny", 6))

	-- shapes
	local ring, cone, line = { kind = "ring", reach = 9 }, { kind = "cone", reach = 14, angle = 120 }, { kind = "line", reach = 45, width = 6 }
	local east = CFrame.new(100, 5, 50) * CFrame.Angles(0, -math.pi / 2, 0) -- looks to +X
	local function at(x, z, y) return Vector3.new(100 + x, 5 + (y or 0), 50 + z) end
	check("a ring", Shapes.inside(ring, east, at(-8.9, 0)) and not Shapes.inside(ring, east, at(9.1, 0)) and Shapes.inside(ring, east, at(9.4, 0), 0.5))
	check("not through the floor", not Shapes.inside(ring, east, at(1, 0, -12)) and Shapes.inside(ring, east, at(1, 0, 3)))
	check("a cone looks where he looks", Shapes.inside(cone, east, at(10, 0)) and Shapes.inside(cone, east, at(5, 8)) and not Shapes.inside(cone, east, at(4, 8)) and not Shapes.inside(cone, east, at(-5, 0)))
	check("a line", Shapes.inside(line, east, at(44, 2.9)) and not Shapes.inside(line, east, at(44, 3.1)) and not Shapes.inside(line, east, at(-1, 0)))
	check("a place that is no number is nowhere", not Shapes.inside(ring, east, Vector3.new(0 / 0, 0, 0)))
	check("who leans or looks up has the same shape", Shapes.inside(cone, east * CFrame.Angles(1.2, 0, 0), at(10, 0)) and Shapes.inside(ring, CFrame.new(0, 0, 0) * CFrame.Angles(math.pi / 2, 0, 0), Vector3.new(5, 0, 0)))
	local all = { at(8, 0), at(2, 0), at(30, 0), at(5, 1) }
	local function same(place) return place end
	check("the nearest first", #Shapes.choose(ring, east, all, same) == 3 and Shapes.choose(ring, east, all, same)[1] == all[2] and #Shapes.choose({ kind = "target", reach = 9 }, east, all, same) == 1)
	local wrong = 0
	for _, shape in { ring, cone, line } do
		local middle = if shape.kind == "ring" then Vector3.zero else Vector3.new(0, 0, -shape.reach / 2)
		for _, corner in Shapes.outline(shape) do
			local inner, outer = east * (middle + (corner - middle) * 0.97), east * (middle + (corner - middle) * 1.12)
			if not Shapes.inside(shape, east, inner) or Shapes.inside(shape, east, outer) then wrong += 1 end
		end
	end
	check(`the mark on the ground is the true edge ({wrong} corners wrong)`, wrong == 0)
	check("the way out", Shapes.way(ring) == 9 and Shapes.way(line) == 6 and not Shapes.known({ kind = "star", reach = 4 }) and not Shapes.known({ kind = "cone", reach = 4 }))

	-- states
	local states = States.new()
	states:put("ana", "slower", 3, 0, 0.5) states:put("ana", "slower", 3, 0, 0.5) states:put("ana", "loaded", 10, 0, 0.75)
	check("two halves are a half", states:pace("ana", 1) == 0.5 and states:pace("ana", 4) == 0.75 and states:pace("ana", 11) == 1)
	states:put("ana", "sits", 1, 1, 0)
	check("who sits, sits", states:pace("ana", 1.5) == 0 and states:next("ana", 1.5) == 2 and states:is("ana", "sits", 1.9) and not states:is("ana", "sits", 2) and states:pace("ana", 2) == 0.5)
	check("asking about later changes nothing", states:pace("ana", 100) == 1 and states:pace("ana", 1.5) == 0)
	states:put("ana", "sits", 0.2, 1.1, 0)
	check("a shorter one does not end the longer one", states:till("ana", "sits", 1.1) == 2)
	states:put("bo", "faster", 5, 0, 1.5) states:put("bo", "slower", 1, 0, 0.6)
	check("faster only when nothing holds him", states:pace("bo", 0.5) == 0.6 and states:pace("bo", 1.5) == 1.5)
	states:put("bo", "hidden", 2, 0) states:clear("bo", "faster")
	check("a state without a pace, and an end before its time", states:is("bo", "hidden", 1) and states:pace("bo", 1.5) == 1 and states:next("bo", 5) == math.huge)

	-- cards
	local card = { name = "Slam", against = "players", time = { tell = 0.35, active = 0.1, rest = 0.4, again = 0 }, shape = ring, does = { { what = "sit", seconds = 1.2 } }, cost = { { what = "leans", seconds = 2.50 } }, card = "Sits for {does.0.seconds} s, leans for {cost.0.seconds} s, {nothing.0.here}." }
	check(`the text has the true numbers: {AbilityCard.text(card)}`, AbilityCard.text(card) == "Sits for 1.2 s, leans for 2.5 s, {nothing.0.here}.")
	check("a sign that is too short for players is told", #AbilityCard.problems("slam", card) == 1 and string.find(AbilityCard.problems("slam", card)[1], "1.06 s", 1, true) ~= nil)
	card.time.tell = 1.1
	local fair = #AbilityCard.problems("slam", card)
	card.against, card.time.tell = "enemies", 0.1
	check("a long one, and one against enemies, is not", fair == 0 and #AbilityCard.problems("slam", card) == 0)
	card.shape, card.time.rest = { kind = "cone", reach = 5 }, "long"
	check("what is missing is named", #AbilityCard.problems("slam", card) == 2 and #AbilityCard.problems("x", {}) == 1)
end, {
	{ "the sign has no length", "Cast", "local due = one.since + time.tell", "local due = one.since" },
	{ "the wait is forgotten", "Cast", "one.wait[id] = due + time.rest + time.again", "" },
	{ "a late step gives a late time", "Cast", "say(who, one, \"go\", due)", "say(who, one, \"go\", now)" },
	{ "nobody remembers an early press", "Cast", "if due - now <= EARLY then", "if false then" },
	{ "once is for ever new", "Cast", "one.used[id] = true", "" },
	{ "a hit breaks what is out already", "Cast", "if one.phase == \"active\" and not held then", "if false then" },
	{ "a cone looks to all sides", "Shapes", "return turned <= math.rad(shape.angle / 2) + more", "return true" },
	{ "a ring reaches through floors", "Shapes", "math.abs(at.Y) <= (shape.high or HIGH) and ", "" },
	{ "the mark is smaller than the blow", "Shapes", "local far, corners = shape.reach * part, {}", "local far, corners = shape.reach * part * 0.9, {}" },
	{ "slow ones add up", "States", "least, most = math.min(least, own)", "least, most = least * own" },
	{ "a shorter one ends the longer one", "States", "if old.till >= till then", "if false then" },
	{ "an unfair sign is not told", "AbilityCard", "if sign < needs - 0.02 then", "if false then" },
})

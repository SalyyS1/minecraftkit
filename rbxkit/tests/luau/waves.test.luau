--!nonstrict
-- Ways, waves and what a device draws of them: both sides must see the same enemy at the same place.
local Lab = require("./lab")
local roblox = require("@lune/roblox")
local Vector3 = roblox.Vector3
local KIT = "@game/ServerScriptService/Kit/"
local WALKERS = {
	walker = { life = 50, speed = 6, pays = 15, harm = 1, size = Vector3.new(2, 4, 2) },
	runner = { life = 20, speed = 12, pays = 5, harm = 2, size = Vector3.new(2, 3, 2) },
}

Lab.suite("waves", function(check, planted)
	local world = Lab.world({ frame = 1 / 30 })
	local s = world:server()
	local Path = s.require("@game/ReplicatedStorage/Kit/Path")

	-- ways
	local corners = { Vector3.new(0, 0, 0), Vector3.new(60, 0, 0), Vector3.new(60, 0, 0), Vector3.new(60, 4, 40), Vector3.new(0, 4, 40) }
	local straight, round = Path.new(corners), Path.new(corners, 8)
	check("the length is the sum of the pieces", math.abs(straight.length - (60 + math.sqrt(40 ^ 2 + 16) + 60)) < 1e-4 and round.length < straight.length and round.length > straight.length - 12)
	check("places along it", straight:at(30) == Vector3.new(30, 0, 0) and select(2, straight:at(30)) == Vector3.new(1, 0, 0) and straight:at(-5) == corners[1] and straight:at(1e9) == corners[5])
	local worst, last = 0, round:at(0)
	for step = 1, 1500 do
		local place, way = round:at(step * 0.1)
		worst = math.max(worst, math.abs((place - last).Magnitude - 0.1), math.abs(way.Magnitude - 1))
		last = place
	end
	check(string.format("steps along it are even, also round corners (%.4f)", worst), worst < 0.02)
	local along, beside = straight:near(Vector3.new(20, 50, 7))
	check("the nearest place", math.abs(along - 20) < 1e-3 and math.abs(beside - 7) < 1e-3 and select(2, straight:near(Vector3.new(60, 4, 45))) < 5.001)
	check("a way of one point is refused", not pcall(Path.new, { Vector3.new(1, 1, 1), Vector3.new(1, 1, 1) }))

	-- waves
	local Waves = s.require(KIT .. "Waves")
	local defeated, reached, cleared, over, passed, left, shows = {}, {}, {}, {}, {}, {}, {}
	check("a wave with an unknown enemy stops the start", not pcall(Waves.start, WALKERS, { ways = { main = straight }, waves = { { { kind = "wizard", count = 1, every = 1 } } } }))
	local rules = {
		ways = { main = round },
		waves = { { { kind = "walker", count = 3, every = 2 } }, { { kind = "runner", count = 4, every = 0.5, after = 1 }, { kind = "walker", count = 1, every = 1 } } },
		life = 10, pause = 5, grow = 2, marks = { main = { shelf = 40 } },
		passed = function(one, name) table.insert(passed, { one = one, name = name }) end,
		left = function(one) table.insert(left, one) end,
		defeated = function(one, by) table.insert(defeated, { one = one, by = by }) end,
		reached = function(one) table.insert(reached, one) end,
		cleared = function(wave) table.insert(cleared, wave) end,
		over = function(wave) table.insert(over, wave) end,
	}
	Waves.start(WALKERS, rules)
	local board = s:service("ReplicatedStorage").State.Waves
	local ann = s:join(1, "Ann")
	local device = s:device(ann)
	local seen = {}
	local Bodies = device.require("@game/ReplicatedStorage/Kit/Bodies")
	local on = {}
	for _, what in { "born", "hurt", "down", "arrived", "gone" } do on[what] = function(body) seen[what] = (seen[what] or 0) + 1 seen.last = body end end
	on.show = function(_, key) table.insert(shows, key) end
	Bodies.start({ walkers = WALKERS, on = on })
	Waves.begin()
	world:run(1)
	check("first there is time to build", board:GetAttribute("Phase") == "Pause" and board:GetAttribute("Life") == 10 and next(Waves.all()) == nil)
	world:run(8.5)
	local count = 0
	for _ in Waves.all() do count += 1 end
	check("then they come one after the other", board:GetAttribute("Phase") == "Wave" and board:GetAttribute("Wave") == 1 and count == 3 and board:GetAttribute("Left") == 3)

	-- the device sees them where the server has them
	local function apart(): number
		local far, drawn = 0, Bodies.all()
		for _, body in drawn do
			local one = Waves.all()[body.id]
			if not one then return 99 end
			local real = round:at(one.from + one.speed * (s:service("Workspace"):GetServerTimeNow() - one.at))
			far = math.max(far, (body.shown.Position - real).Magnitude)
		end
		return if #drawn == 0 then 98 else far
	end
	check(string.format("the device draws them where the server has them (%.2f studs)", apart()), apart() < 0.5)
	local first = Waves.choose(Vector3.new(0, 0, 0), 500, "first")
	local final = Waves.choose(Vector3.new(0, 0, 0), 500, "last")
	check("a tower finds the first and the last", first.place.X > final.place.X and first.id < final.id and Waves.choose(Vector3.new(500, 0, 500), 20, "first") == nil and Waves.choose(final.place, 500, "near") == final)
	local before = first.place.X
	Waves.slow(first.id, 0.5, 2)
	Waves.slow(first.id, 0.5, 1)
	world:run(1)
	check("slowed it needs twice the time", math.abs(first.place.X - before - 3) < 0.8 and apart() < 0.5)
	world:run(4)
	check("and then it goes on as before", first.speed == 6 and apart() < 0.5 and math.abs(first.place.X - before - 3 - 3 - 18) < 1.2)
	local messages = 0
	for _, sent in s.sent do if sent.name == "kitWaves" then messages += 1 end end
	check(`three walkers for five seconds cost {messages} messages`, messages < 10)

	-- hurting
	local hurt, dead = Waves.hurt(first.id, 20, ann)
	world:run(0.3)
	check("hurt, and the device knows it", hurt and not dead and seen.hurt == 1 and math.abs(seen.last.life - 0.6) < 1e-6)
	hurt, dead = Waves.hurt(first.id, 40, ann)
	check("defeated once", hurt and dead and not Waves.hurt(first.id, 40, ann) and not Waves.hurt(final.id, 0 / 0) and #defeated == 1 and defeated[1].by == ann and defeated[1].one.pays == 15)
	world:run(0.3)
	check("its body is gone", seen.down == 1 and #Bodies.all() == 2)
	-- somebody comes in the middle
	local ben = s:join(2, "Ben")
	local other = s:device(ben)
	local Late = other.require("@game/ReplicatedStorage/Kit/Bodies")
	Late.start({ walkers = WALKERS })
	world:run(0.5)
	check("a late guest sees all that are there", #Late.all() == 2 and (Late.all()[1].shown.Position - Bodies.all()[1].shown.Position).Magnitude < 0.3 or (Late.all()[1].shown.Position - Bodies.all()[2].shown.Position).Magnitude < 0.3)
	-- they arrive
	for _ = 1, 60 do if board:GetAttribute("Phase") ~= "Pause" then world:run(0.5) end end
	check("who arrives hurts the base once", #reached == 2 and board:GetAttribute("Life") == 8 and seen.arrived == 2 and #Bodies.all() == 0)
	check("the wave is over, a pause follows", cleared[1] == 1 and board:GetAttribute("Phase") == "Pause")
	Waves.next()
	world:run(4)
	check("nobody has to wait for the end of the pause", board:GetAttribute("Wave") == 2 and board:GetAttribute("Left") == 5)
	world:run(40)
	check("an unwatched base falls", board:GetAttribute("Phase") == "Over" and board:GetAttribute("Life") == 0 and #over == 1)
	world:run(60)
	check("and nothing goes on after that", #over == 1 and board:GetAttribute("Left") == 0)
	Waves.begin()
	world:run(0.5) Waves.next() world:run(6)
	for _ = 1, 2 do for id in Waves.all() do Waves.hurt(id, 1e6) end world:run(0.5) end
	Waves.next() world:run(4)
	for id in Waves.all() do Waves.hurt(id, 1e6) end world:run(0.5)
	Waves.next() world:run(0.5)
	local strong = 0
	for _, one in Waves.all() do strong = math.max(strong, one.most) end
	check(`after the last wave of the table they get stronger ({strong})`, board:GetAttribute("Wave") == 3 and strong == 100)
	local parts = 0
	for _, part in device.see(s:service("Workspace")):GetDescendants() do if part.Name == "Eye" then parts += 1 end end
	check("bodies are used again", #Bodies.all() > 0 and parts == #Bodies.all() * 2 + #Late.all() * 2)
	-- pushed, stopped, hurried, turned round
	rules.pause = 1e6
	Waves.begin() world:run(0.5)
	table.clear(passed) table.clear(left) table.clear(shows)
	local before2 = #reached
	local thief = Waves.add("walker", "main")
	local function along() return (round:near(thief.place)) end
	world:run(5)
	local at = along()
	Waves.push(thief.id, 6)
	world:run(0.1)
	local halfway = apart()
	world:run(0.4)
	check(string.format("a push throws it six studs back (%.1f)", at - along()), math.abs(at - along() - 6 + 0.25 * 6) < 1.3 and halfway < 3.5 and apart() < 0.3)
	Waves.pace(thief.id, 0, 1.2) at = along() world:run(1)
	check("it sits where it is", math.abs(along() - at) < 0.7 and apart() < 0.2)
	Waves.pace(thief.id, 0, 1) world:run(0.6) check("a second blow makes it sit longer", math.abs(along() - at) < 0.7)
	world:run(0.55) at = along() Waves.pace(thief.id, 1.5, 2) Waves.pace(thief.id, 1.5, 2) world:run(2)
	check(string.format("in a hurry it makes nine studs a second, not more (%.1f)", along() - at), math.abs(along() - at - 18) < 1.2 and apart() < 0.3)
	world:run(0.5)
	check("a mark on the way is told once", #passed == 1 and passed[1].one == thief and passed[1].name == "shelf")
	Waves.show(thief.id, "loaf", true) Waves.pace(thief.id, -1, math.huge)
	at = along() world:run(1)
	check("with the loaf it goes home, and the device sees both", math.abs(at - along() - 6) < 0.9 and apart() < 0.3 and #shows == 1 and shows[1] == "loaf" and Bodies.find("walkers", thief.id).data.loaf == true)
	local cid = s:join(3, "Cid")
	local third = s:device(cid).require("@game/ReplicatedStorage/Kit/Bodies")
	third.start({ walkers = WALKERS }) world:run(0.4)
	local copy = third.find("walkers", thief.id)
	check("who comes later sees it too, at the same place", copy and copy.data.loaf == true and (copy.shown.Position - Bodies.find("walkers", thief.id).shown.Position).Magnitude < 0.1)
	Waves.pace(thief.id, 0, 1) at = along() world:run(0.9)
	check("a thief on his way home can be stopped", math.abs(along() - at) < 0.7)
	world:run(1) Waves.push(thief.id, 1000 - 1) world:run(0.4)
	local home = along()
	world:run(0.4)
	check("nobody is pushed out of the world, and who is home is gone", home < 0.1 and #left == 1 and left[1] == thief and Waves.get(thief.id) == nil and #reached == before2)
	local life = board:GetAttribute("Life")
	Waves.base(-1) world:run(0.2)
	check("the game itself may change the life of the base", board:GetAttribute("Life") == life - 1 and Waves.base(1e9) == 10)
	local wild = Waves.add("runner", "main")
	for index = 1, 60 do
		Waves.push(wild.id, index % 7) Waves.pace(wild.id, (index % 5) / 2 - 0.5, 0.3) Waves.pace(wild.id, 0 / 0, 5) world:run(0.13)
	end
	world:run(1.2)
	check("sixty wild changes later both sides still agree", Waves.get(wild.id) == nil or (apart() < 0.3 and wild.speed == 12))
	check("no error on the way", s:loud("error") == "")
	s:die()
end, {
	{ "an even step becomes uneven", "Path", "local long = math.max(1e-6, sums[high] - sums[low])", "local long = sums[high] - sums[low] + 0.3" },
	{ "slowing is forgotten by the devices", "Waves", "table.insert(news, { \"speed\", one.id, one.from, one.at, one.speed, one.till, one.after })", "" },
	{ "slower for ever", "Waves", "math.min(states:next(one, time), if one.shoved", "math.min(math.huge, if one.shoved" },
	{ "slowing moves them back", "Waves", "one.from, one.at = where(one, time), time", "one.at = time" },
	{ "a state ends at the next step and not at its moment", "Waves", "steer(one, one.till, true)", "steer(one, time, true)" },
	{ "a thief on his way home cannot be stopped", "Waves", "states:pace(one, time) * (if states:is(one, TURNED, time) then -1 else 1)", "(if states:is(one, TURNED, time) then -1 else states:pace(one, time))" },
	{ "a push has no end", "Waves", "one.shoved, shoves[one] = time + SHOVE, -studs / SHOVE", "one.shoved, shoves[one] = time + 60, -studs / SHOVE" },
	{ "a mark is passed at every step", "Waves", "one.passed[name] = true", "" },
	{ "who runs away never gets away", "Waves", "gone(one, \"left\")", "" },
	{ "a note stays on the server", "Waves", "table.insert(news, { \"show\", id, key, value })", "" },
	{ "a late guest does not see the notes", "Waves", "one.till, one.after, one.shown }", "one.till, one.after }" },
	{ "a defeat is paid twice", "Waves", "gone(one, \"defeated\")", "" },
	{ "who arrives hurts the base at every step", "Waves", "gone(one, \"arrived\")", "" },
	{ "a late guest sees nothing", "Waves", "table.insert(all, birth(one))", "" },
	{ "the base never falls", "Waves", "if phase == \"Wave\" and life <= 0 then", "if false then" },
	{ "bodies stay for ever", "Bodies", "body.model.Parent = nil", "" },
	{ "the last wave does not grow", "Waves", "(settings.grow or 1.2) ^ math.max(0, wave - #settings.waves)", "1" },
})

--!nonstrict
-- Many enemies as numbers: packing, squares, what they want, where they walk, what a server and a line have to carry.
local Lab = require("./lab")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame
local KIT = "@game/ServerScriptService/Kit/"
local ENEMIES = {
	slime = { life = 30, harm = 8, size = Vector3.new(3, 3, 3), speed = 11, sight = 60, angle = 200, react = 0.5, reach = 5, windup = 0.5, every = 1.4, leash = 120, stroll = 12 },
	guard = { life = 50, harm = 5, size = Vector3.new(3, 5, 3), speed = 11, sight = 60, angle = 120, reach = 5, every = 1.4 },
	bat = { life = 10, harm = 3, size = Vector3.new(2, 2, 2), speed = 15, sight = 80, reach = 4, windup = 0.3, every = 1, leash = 200 },
}
local Things = require("./lab/things")

local function wall(server, place, size)
	local part = Things.new(server, "Part")
	part.Name, part.Size, part.CFrame, part.Anchored = "Wall", size, CFrame.new(place), true
	part.Parent = server:service("Workspace")
	return part
end
local function flat(a, b) return math.sqrt((a.X - b.X) ^ 2 + (a.Z - b.Z) ^ 2) end

local function start(world, options)
	local s = world:server()
	s.crowd, s.damage = s.require(KIT .. "Crowd"), s.require(KIT .. "Damage")
	s.damage.start({ protect = 0 })
	local given = options or {}
	if given.flat ~= false then given.ground = function(x, z) return if math.abs(x) < 600 and math.abs(z) < 600 then 0 else nil end end
	s.crowd.start(ENEMIES, given)
	return s
end

Lab.suite("crowd", function(check, planted)
	local world = Lab.world({ frame = 1 / 30 })

	-- squares
	local tools = world:server()
	local Grid = tools.require("@game/ReplicatedStorage/Kit/Grid")
	local grid, spots = Grid.new(16), {}
	local wrong = 0
	for round = 1, if planted then 300 else 3000 do
		local id = math.random(1, 200)
		if math.random() < 0.15 then
			grid:remove(id) spots[id] = nil
		else
			local x, z = math.random(-300, 300) + math.random(), math.random(-300, 300) + math.random()
			grid:put(id, x, z) spots[id] = { x, z }
		end
		if round % 50 == 0 then
			local x, z, reach, count, seen = math.random(-300, 300), math.random(-300, 300), math.random(1, 120), 0, {}
			for _, spot in spots do if (spot[1] - x) ^ 2 + (spot[2] - z) ^ 2 <= reach * reach then count += 1 end end
			for _, who in grid:near(x, z, reach) do count -= 1 if seen[who] then wrong += 1 end seen[who] = true end
			if count ~= 0 then wrong += 1 end
		end
	end
	check("squares find the same as looking at everybody", wrong == 0)

	-- packing
	local Wire = tools.require("@game/ReplicatedStorage/Kit/CrowdWire")
	local wire, worst = Wire.new(ENEMIES), 0
	local list = {}
	for id = 1, 80 do
		list[id] = { id = id * 800, kind = if id % 2 == 0 then "bat" else "slime", place = Vector3.new(math.random() * 8000 - 4000, math.random() * 3000 - 900, math.random() * 8000 - 4000), look = math.random() * 20 - 10, life = math.random(1, 30), most = 30, state = Wire.STATES[id % 8 + 1] }
	end
	list[1].life = 0.01 list[2].life = 0
	local message = wire.write(list, 1, 80)
	for index, seen in wire.read(message) do
		local one = list[index]
		worst = math.max(worst, (seen.place - one.place).Magnitude, math.abs((seen.look - one.look + math.pi) % (2 * math.pi) - math.pi) * 3)
		if seen.id ~= one.id or seen.kind ~= one.kind or seen.state ~= one.state or math.abs(seen.life - one.life / 30) > 0.04 then worst = 99 end
	end
	check(string.format("packing and unpacking give the same (%.3f)", worst), worst < 0.15)
	check("nearly dead is not dead", wire.read(message)[1].life > 0 and wire.read(message)[2].life == 0)
	check("80 fit into one unreliable message", buffer.len(message) == 880 and tools.require("@game/ReplicatedStorage/Kit/Checks").size({ message }) <= 900)

	-- one enemy and one player
	local s = start(world, { stroll = 0 })
	local Crowd = s.crowd
	local ann = s:join(1, "Ann", { place = Vector3.new(0, 3, -40) })
	local one = Crowd.add("slime", Vector3.new(0, 0, 0))
	one.look = 0 -- it looks along -Z, where Ann stands
	local states, noticed = { one.state }, nil
	for _ = 1, 60 do
		world:run(1 / 30)
		if one.state ~= states[#states] then table.insert(states, one.state) end
		if one.state == "notice" then noticed = noticed or world.clock.now elseif one.state == "chase" and noticed then noticed, one.waited = nil, world.clock.now - noticed end
	end
	check(`it rests, notices and then chases ({table.concat(states, ", ")})`, table.concat(states, " ") == "rest notice chase" and one.waited >= 0.4 and one.mind.target == ann)
	world:run(2.8)
	check("it comes, stops in reach and does not push the player away", flat(one.place, Vector3.new(0, 0, -40)) < 6.6 and flat(one.place, Vector3.new(0, 0, -40)) > 2)
	local before, swings, since = ann.Character.Humanoid.Health, 0, nil
	while one.state == "swing" or one.state == "strike" do world:run(1 / 30) end -- begin between two blows
	before = ann.Character.Humanoid.Health
	local long, early, life = {}, 0, before
	for _ = 1, 300 do
		world:run(1 / 30)
		if ann.Character.Humanoid.Health < life and one.state == "swing" then early += 1 end
		life = ann.Character.Humanoid.Health
		if one.state == "swing" and not since then since = world.clock.now swings += 1 end
		if one.state ~= "swing" and since then table.insert(long, world.clock.now - since) since = nil end
	end
	local hits = (before - ann.Character.Humanoid.Health) / 8
	check(`blows can be seen coming and land once each ({swings} swings, {hits} hits)`, hits >= 5 and hits <= swings and swings - hits <= 1 and early == 0 and math.min(table.unpack(long)) >= 0.4)
	check("and not more often than its table says", swings <= 10 / 1.4 + 1)
	-- it sits
	while one.state ~= "swing" do world:run(1 / 30) end
	before = ann.Character.Humanoid.Health
	local spot = one.place
	Crowd.pace(one.id, 0, 3) Crowd.pace(one.id, 0, 1) world:run(2.8)
	local sat, whole = flat(one.place, spot), ann.Character.Humanoid.Health == before
	world:run(2.5)
	check("it sits for three seconds, a blow it had begun comes to nothing, then it strikes again", sat < 0.01 and whole and ann.Character.Humanoid.Health < before)
	-- stepping back during the swing
	before = ann.Character.Humanoid.Health
	local dodged = 0
	for _ = 1, 400 do
		world:run(1 / 30)
		if one.state == "swing" and dodged < 2 and flat(one.place, ann.Character:GetPivot().Position) < 7 then
			dodged += 1
			ann.Character:PivotTo(ann.Character:GetPivot() + Vector3.new(if dodged == 1 then 14 else -14, 0, 0))
			before = ann.Character.Humanoid.Health
			world:run(0.75)
			if ann.Character.Humanoid.Health ~= before then dodged = -10 end
		end
	end
	check("who steps back in time is not hit", dodged == 2)
	-- hurting
	local hurt, over = Crowd.hurt(one.id, 10, ann, "sword", Vector3.new(4, 0, 0))
	check("it can be hurt", hurt and not over and one.life == 20 and one.sums[ann] == 10)
	check("broken numbers do nothing", not Crowd.hurt(one.id, 0 / 0) and not Crowd.hurt(one.id, -5) and not Crowd.hurt(one.id, math.huge) and not Crowd.hurt(777, 5) and one.life == 20)
	hurt, over = Crowd.hurt(one.id, 25, ann)
	check("the last blow is the end, once", hurt and over and one.state == "down" and not Crowd.hurt(one.id, 25, ann) and #Crowd.near(one.place, 5) == 0)
	world:run(1.5)
	check("then it is gone", Crowd.count() == 0 and Crowd.get(one.id) == nil)

	-- what it sees
	local behind = Crowd.add("guard", Vector3.new(100, 0, 100))
	behind.look = 0
	s:appear(ann, Vector3.new(100, 3, 130)) -- behind its back, and with full life
	world:run(3)
	local first = behind.state
	behind.look = math.pi
	world:run(2)
	check("nobody is noticed behind its back, but in front of it", first == "rest" and behind.mind.target == ann)
	Crowd.clear()
	wall(s, Vector3.new(200, 5, 110), Vector3.new(40, 20, 2))
	local blind = Crowd.add("bat", Vector3.new(200, 0, 100))
	ann.Character:PivotTo(CFrame.new(200, 3, 120))
	world:run(3)
	check("nor through a wall", blind.state == "rest" and blind.mind.target == nil)
	Crowd.hurt(blind.id, 1, ann)
	world:run(8)
	check(`hit from behind the wall it comes round it ({blind.place})`, blind.place.Z > 111 and flat(blind.place, ann.Character:GetPivot().Position) < 8)
	Crowd.clear()

	-- forty from one door
	s:appear(ann, Vector3.new(0, 3, 300))
	for _ = 1, 40 do Crowd.add("bat", Vector3.new(0, 0, 230)) end
	world:run(4)
	local pairs = 0
	local flock = Crowd.near(Vector3.new(0, 0, 300), 100)
	for _, a in flock do for _, b in flock do if a.id < b.id and flat(a.place, b.place) < 0.7 then pairs += 1 end end end
	check(`forty that come out of one door spread out ({pairs} pairs inside each other)`, #flock == 40 and pairs < 20)
	Crowd.clear()

	-- the way home
	local far = Crowd.add("bat", Vector3.new(-300, 0, 0))
	s:appear(ann, Vector3.new(-300, 3, -30))
	local gone = 0
	for step = 1, 40 do
		world:run(1)
		ann.Character:PivotTo(CFrame.new(-300 + math.min(step, 32) * 13, 3, -30))
		gone = math.max(gone, flat(far.place, Vector3.new(-300, 0, 0)))
	end
	world:run(20)
	check(`at the end of its leash it goes home ({gone // 1} studs away)`, gone > 60 and gone < 230 and flat(far.place, Vector3.new(-300, 0, 0)) < 6 and far.state == "rest")
	Crowd.clear()
	local edge = Crowd.add("bat", Vector3.new(580, 0, 0))
	s:appear(ann, Vector3.new(640, 3, 0))
	world:run(6)
	check(`nobody walks over the edge of the world ({edge.place.X // 1})`, edge.place.X < 600.01 and edge.place.X > 585)
	Crowd.clear()
	s:die()

	-- without a height function: rays, a cliff, a step, water
	local r = start(world, { flat = false })
	wall(r, Vector3.new(0, -1, 0), Vector3.new(200, 2, 200))
	wall(r, Vector3.new(0, 1, 60), Vector3.new(200, 2, 40)) -- a step of two studs
	local ben = r:join(2, "Ben", { place = Vector3.new(0, 5, 60) })
	local climber = r.crowd.add("bat", Vector3.new(0, 0, 10))
	world:run(6)
	check("it climbs a small step", climber.place.Y == 2 and flat(climber.place, Vector3.new(0, 0, 60)) < 8)
	ben.Character:PivotTo(CFrame.new(0, 5, 160))
	world:run(6)
	check(`and stops at a cliff ({climber.place.Z // 1})`, climber.place.Z < 102.1 and climber.place.Z > 90 and climber.place.Y == 0)
	r:die()

	-- many of them: nobody inside another, nobody outside, everybody with somebody in front of him attacks
	local m = start(world, { most = 1000 })
	local many = if planted then 150 else 300
	local people = {}
	for id = 1, 10 do people[id] = m:join(id, "P" .. id, { place = Vector3.new(id * 90 - 500, 3, 0) }) end
	for id = 1, many do m.crowd.add(if id % 3 == 0 then "bat" else "slime", Vector3.new((id * 37) % 900 - 450, 0, (id * 53) % 120 - 60)) end
	world:run(12)
	local all = m.crowd.near(Vector3.new(0, 0, 0), 2000)
	local inside, outside, idle = 0, 0, 0
	for _, a in all do
		if math.abs(a.place.X) > 600 or math.abs(a.place.Z) > 600 or a.place.Y ~= 0 then outside += 1 end
		for _, b in all do if a.id < b.id and flat(a.place, b.place) < 0.7 then inside += 1 end end
		for _, player in people do
			if flat(a.place, player.Character:GetPivot().Position) < 15 and (a.state == "rest" or a.state == "walk") and player.Character.Humanoid.Health > 0 then idle += 1 end
		end
	end
	check(`{#all} enemies: {inside} inside another, {outside} outside, {idle} asleep beside a player`, #all == many and inside <= 12 and outside == 0 and idle <= 6)

	-- what one device gets
	local device = m:device(people[5])
	local Bodies = device.require("@game/ReplicatedStorage/Kit/CrowdWire")
	local got, unpack = {}, Bodies.new(ENEMIES)
	Bodies.lines().kitCrowd:listen(function(text) for _, seen in unpack.read(text) do got[seen.id] = seen end end)
	local from = #m.sent
	world:run(1)
	local bytes, messages = 0, 0
	for index = from + 1, #m.sent do
		local sent = m.sent[index]
		if sent.player == people[5] and sent.name == "kitCrowd" then bytes += buffer.len(sent.args[1]) messages += 1 end
	end
	local missing, near = 0, m.crowd.near(people[5].Character:GetPivot().Position, 140)
	for _, one in near do if not got[one.id] or (got[one.id].place - one.place).Magnitude > 4 then missing += 1 end end
	check(`a device hears of all {#near} near it: {messages} messages, {bytes // 100 / 10} kB a second`, #near > 40 and missing == 0 and bytes < 25000 and messages <= 40)
	check("no error on the way", m:loud("error") == "")
	m:die()
end, {
	{ "a square forgets who left", "Grid", "last.index = spot.index", "" },
	{ "only the square itself is asked", "Grid", "for column = (x - reach) // size, (x + reach) // size do", "for column = x // size, x // size do" },
	{ "wounded enemies look dead", "CrowdWire", "math.ceil(one.life / one.most * 31)", "math.floor(one.life / one.most * 31)" },
	{ "they attack without a warning", "Crowd", "if one.state == \"strike\" and before ~= \"strike\" and", "if one.state == \"swing\" and before ~= \"swing\" and" },
	{ "blows land without a pause", "Brain", "now - mind.struck >= kind.every - (kind.windup or 0.4)", "true" },
	{ "who steps back is hit all the same", "Crowd", "see.far <= kind.reach * 1.25", "true" },
	{ "they see through walls", "Legs", "return workspace:Raycast(from, to - from, rule) == nil", "return true" },
	{ "they have eyes in the back", "Crowd", "local inside = far < 6 or", "local inside = true or" },
	{ "they walk off the world", "Legs", "if not ground or ground > y + UP or ground < y - DOWN then", "ground = ground or 0 if false then" },
	{ "they stand inside each other", "Legs", "local step = along + push * 0.8", "local step = along" },
	{ "they never go home", "Brain", "local tooFar = see.fromHome > (kind.leash or math.huge)", "local tooFar = false" },
	{ "who sits goes on", "Crowd", "if states:pace(one, now) == 0 then", "if false then" },
	{ "a dead one is paid twice", "Crowd", "if not one or one.state == \"down\" or", "if not one or" },
})

--!nonstrict
-- Blows and shots: the rules of a weapon, lines and boxes, slow lines, walls, teams, and everything a cheater may send.
local Lab = require("./lab")
local Forge = require("./lab/forge")
local Things = require("./lab/things")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame
local KIT = "@game/ServerScriptService/Kit/"
local WEAPONS = {
	rifle = { every = 0.12, damage = 10, far = 5, range = 200, head = 2, magazine = 6, reload = 1.5 },
	shotgun = { every = 0.9, damage = 5, range = 60, pellets = 8, spread = 4, magazine = 2, reload = 2 },
	sword = { every = 0.6, damage = 25, box = Vector3.new(6, 6, 8), delay = 0.15, push = 40 },
}

Lab.suite("combat", function(check, planted)
	local world = Lab.world()
	local s = world:server()
	local HitTest, FireControl = s.require(KIT .. "HitTest"), s.require(KIT .. "FireControl")
	local NAN = 0 / 0

	-- lines and boxes, against slow counting along the line
	local wrong = 0
	for _ = 1, if planted then 60 else 300 do
		local frame = CFrame.new(math.random(-20, 20), math.random(-10, 10), math.random(-20, 20)) * CFrame.Angles(math.random() * 6, math.random() * 6, math.random() * 6)
		local size = Vector3.new(math.random() * 5 + 0.5, math.random() * 5 + 0.5, math.random() * 5 + 0.5)
		local origin = Vector3.new(math.random(-40, 40), math.random(-20, 20), math.random(-40, 40))
		local aim = frame.Position + Vector3.new(math.random() * 6 - 3, math.random() * 6 - 3, math.random() * 6 - 3)
		local direction = (aim - origin).Unit
		local at, slow = HitTest.box(origin, direction, 60, frame, size), nil
		for step = 0, 1200 do
			if HitTest.inside(origin + direction * step * 0.05, frame, size) then slow = step * 0.05 break end
		end
		if (slow and not at) or (slow and math.abs(slow - at) > 0.051) or (at and not slow and HitTest.box(origin, direction, 60, frame, size - Vector3.one * 0.12)) then wrong += 1 end
	end
	check(`lines meet turned boxes where they really are ({wrong} wrong)`, wrong == 0)
	local broken = 0
	for _, direction in { Vector3.new(), Vector3.new(NAN, NAN, NAN), Vector3.new(0, 0, -5), Vector3.new(math.huge, 0, 0), Vector3.new().Unit } do
		if HitTest.box(Vector3.new(0, 0, 9), direction, 100, CFrame.new(), Vector3.new(4, 4, 4)) or HitTest.first(Vector3.new(0, 0, 9), direction, 100, { { who = 1, frame = CFrame.new(), size = Vector3.new(4, 4, 4) } }) then broken += 1 end
	end
	check("a direction without length hits nobody", broken == 0)
	local head, body, behind = { who = "head", head = true, frame = CFrame.new(0, 0, -20), size = Vector3.one }, { who = "body", frame = CFrame.new(0, 0, -12), size = Vector3.one }, { who = "behind", frame = CFrame.new(0, 0, 5), size = Vector3.one }
	for _, order in { { head, body, behind }, { behind, body, head } } do
		local line = HitTest.first(Vector3.new(0, 0, 0), Vector3.new(0, 0, -1), 100, order)
		check("the nearest counts, not the head", line.box.who == "body" and math.abs(line.at - 11.5) < 1e-6)
	end

	-- the rules of a weapon
	local control = FireControl.new(WEAPONS)
	check("empty hands shoot nothing", (control:shoot("a", 1)) == nil)
	control:hold("a", "rifle", 0)
	check("a weapon needs a moment to come out", (control:shoot("a", 0.1)) == nil and control:shoot("a", 0.3) == "rifle")
	local shots = 0
	for index = 1, 50 do if control:shoot("a", 0.3 + index * 0.001) then shots += 1 end end
	check(`fifty at once are no more than two ({shots + 1})`, shots <= 1)
	control:hold("b", "rifle", 0)
	shots = 0
	for index = 0, 5 do if control:shoot("b", 1 + index * 0.12 + (if index % 2 == 0 then 0.06 else 0)) then shots += 1 end end
	check("an honest rhythm on a shaky line loses nothing", shots == 6)
	check("empty is empty, and reloads by itself", select(2, control:shoot("b", 3)) == "empty" and select(2, control:shoot("b", 3.5)) == "reloading" and control:shoot("b", 4.6) == "rifle" and control:left("b", 4.6) == 5)
	check("a cheater does not reload faster by asking often", (function() control:reload("b", 5) control:reload("b", 5.7) return select(2, control:shoot("b", 6.4)) == "reloading" and control:shoot("b", 6.6) == "rifle" end)())
	control:hold("c", "shotgun", 0) control:shoot("c", 1) control:hold("c", "sword", 1) control:hold("c", "shotgun", 1.01)
	check("changing the weapon does not make it ready sooner", (control:shoot("c", 1.4)) == nil and control:shoot("c", 2) == "shotgun")
	check("nor full", control:left("c", 2) == 0)
	local rate = 0
	control:hold("d", "sword", 0)
	for tick = 0, 60 * 20 do if control:shoot("d", 1 + tick / 60) then rate += 1 end end
	check(`a held button gives the speed of the table ({rate} in 20 s)`, rate >= 32 and rate <= 35)

	-- people
	local Net = s.require("@game/ReplicatedStorage/Kit/Net")
	local Messages = Net.define({
		strike = { from = "client", rate = 6 },
		shoot = { from = "client", rate = 20, args = { Net.whole(1, 1e9), Net.direction(), Net.number(0, 1e11) } },
		reload = { from = "client", rate = 2 },
		ammo = { from = "server", args = { Net.whole(0, 1e6), Net.whole(0, 1e6), Net.number(0, 1e11) } },
		hit = { from = "server", args = { Net.vector(), Net.number(0, 1e6), Net.flag(), Net.flag() } },
		hurt = { from = "server", args = { Net.vector(), Net.number(0, 1e6), Net.vector() } },
		shot = { from = "server", unreliable = true, args = { Net.object("Player"), Net.id(24), Net.direction() } },
	})
	local Combat, Damage, History = s.require(KIT .. "Combat"), s.require(KIT .. "Damage"), s.require(KIT .. "History")
	local friends, defeats, allowed = {}, {}, true
	Damage.start({ protect = 3, message = Messages.hurt, friends = function(a, b) return friends[a] ~= nil and friends[a] == friends[b] end })
	Damage.onDefeat(function(victim, by, how, helpers) table.insert(defeats, { victim = victim, by = by, how = how, helpers = helpers }) end)
	Combat.start({ messages = Messages, weapons = WEAPONS, allowed = function() return allowed end })
	local ann, ben, cid = s:join(1, "Ann", { ping = 0.05, place = Vector3.new(0, 3, 0) }), s:join(2, "Ben", { place = Vector3.new(0, 3, -40) }), s:join(3, "Cid", { place = Vector3.new(300, 3, 0) })
	local function now() return s:service("Workspace"):GetServerTimeNow() end
	local function life(player) return player.Character.Humanoid.Health end
	local function arrive(places: { [any]: any }) -- new figures, full life, no protection
		for player, place in places do s:appear(player, place) end
		world:run(0.05)
		for player in places do Damage.protect(player, 0) end
	end
	local number = 0
	local function shoot(player, at, ping, options)
		number += 1
		local from = player.Character.Head.Position
		s:hear(player, "shoot", (options and options.number) or number, (at - from).Unit, now() - (ping or 0.05) / 2)
		world:run(0.02)
	end
	Combat.hold(ann, "rifle") Combat.hold(ben, "rifle")
	world:run(0.5)
	check("the device hears what is in the weapon", s:got(ann, "ammo")[1][1] == 6 and ann:GetAttribute("Weapon") == "rifle")
	shoot(ann, Vector3.new(0, 3, -40))
	check("who has just arrived cannot be hurt", life(ben) == 100 and ben:GetAttribute("Protected") == true)
	world:run(3)
	shoot(ann, Vector3.new(0, 3, -40))
	check("a shot at the body", math.abs(life(ben) - (100 - 9.0)) < 0.2 and ben:GetAttribute("Protected") == false)
	check("both devices hear of it", s:got(ann, "hit")[1][2] > 8.9 and s:got(ann, "hit")[1][3] == false and s:got(ben, "hurt")[1][1].Z > -5)
	world:run(0.2)
	local before = life(ben)
	shoot(ann, Vector3.new(0, 4.6, -40))
	check("a shot at the head counts double", math.abs(before - life(ben) - 18) < 0.4 and s:got(ann, "hit")[2][3] == true)
	before = life(ben)
	shoot(ann, Vector3.new(0, 3, -40), nil, { number = 2 })
	check("the same shot number counts once", life(ben) == before)
	shoot(ann, Vector3.new(0, 3, 40))
	check("a shot the other way hits nobody", life(ben) == before)
	-- a wall
	local wall = Things.new(s, "Part")
	wall.Name, wall.Size, wall.CFrame, wall.Parent = "Wall", Vector3.new(20, 20, 1), CFrame.new(0, 5, -20), s:service("Workspace")
	world:run(0.3)
	shoot(ann, Vector3.new(0, 3, -40))
	check("nobody is hit through a wall", life(ben) == before)
	wall.CanCollide = false
	world:run(2.2) Messages.reload:listen(function() end) s:hear(ann, "reload") world:run(2)
	shoot(ann, Vector3.new(0, 3, -40))
	check("leaves stop no shot, and reloading works", life(ben) < before)
	wall:Destroy()
	-- teams, the wrong moment, dead ones
	before = life(ben)
	friends[ann], friends[ben] = "red", "red"
	world:run(0.2) shoot(ann, Vector3.new(0, 3, -40))
	check("friends are not hurt", life(ben) == before)
	friends[ben] = "blue"
	allowed = false
	world:run(0.2) shoot(ann, Vector3.new(0, 3, -40))
	allowed = true
	check("not outside the round", life(ben) == before)

	-- slow lines: somebody runs across, the shooter aims at the picture he sees
	local function run(ping: number, late: number): number
		arrive({ [ben] = Vector3.new(-30, 3, -40), [ann] = Vector3.new(0, 3, 0) })
		Things.state[ann].ping = ping
		Combat.hold(ann, "sword") Combat.hold(ann, "rifle") s:hear(ann, "reload")
		local places, hits, fired = {}, 0, 0
		for frame = 1, 220 do
			local x = -30 + frame / 60 * 16
			ben.Character:PivotTo(CFrame.new(x, 3, -40))
			world:run(1 / 60)
			places[frame] = x
			if frame > 130 and frame % 16 == 0 and fired < 5 then
				fired += 1
				local seen = places[frame - math.round(late * 60)]
				local was = life(ben)
				shoot(ann, Vector3.new(seen + (if late == 0 then 0 elseif fired % 2 == 0 then 1.2 else -1.2), 3, -40), ping) -- at his edges
				places[frame] = x
				if life(ben) < was then hits += 1 end
			end
		end
		return hits
	end
	local slow = not planted or planted[2] == "History"
	for _, ping in if slow then { 0.02, 0.1, 0.25 } else {} do
		check(`with a ping of {ping * 1000} ms an honest player hits what he sees`, run(ping, ping + 0.1) == 5)
	end
	if slow then check("and not the place where the other one is now", run(0.25, 0) == 0) end
	Things.state[ann].ping = 0.05
	local moment = History.moment(ann, now() - 60)
	check("an old click time does not open the past", now() - moment < 0.25 and now() - History.moment(ann, now() + 60) <= 0.001)

	-- a shotgun
	arrive({ [ben] = Vector3.new(0, 3, -15), [ann] = Vector3.new(0, 3, 0) })
	Combat.hold(ann, "shotgun") world:run(1)
	local messages = #s:got(ann, "hit")
	shoot(ann, Vector3.new(0, 2.5, -15))
	check(`eight pellets are one blow ({100 - life(ben)})`, 100 - life(ben) >= 25 and #s:got(ann, "hit") == messages + 1)

	-- a sword
	local function face(player, to) player.Character:PivotTo(CFrame.lookAt(player.Character:GetPivot().Position, to)) end
	arrive({ [ben] = Vector3.new(0, 3, -6), [ann] = Vector3.new(0, 3, 0), [cid] = Vector3.new(0, 3, 6) })
	Combat.hold(ann, "sword") face(ann, Vector3.new(0, 3, -10)) world:run(1)
	s:hear(ann, "strike") world:run(0.1)
	local soon = life(ben)
	world:run(0.2)
	check("a blow needs a moment, hits who stands in front and nobody behind", soon == 100 and life(ben) == 75 and life(cid) == 100)
	check("he is pushed away from the attacker", s:got(ben, "hurt")[#s:got(ben, "hurt")][3].Z < -30)
	ben.Character:PivotTo(CFrame.new(0, 3, -14)) world:run(1)
	s:hear(ann, "strike") world:run(0.5)
	check("a sword does not reach far", life(ben) == 75)
	for _ = 1, 30 do s:hear(ann, "strike") end
	ben.Character:PivotTo(CFrame.new(0, 3, -5)) world:run(0.4)
	check(`thirty blows at once are one or two ({75 - life(ben)})`, life(ben) >= 25)
	Combat.hold(ann, nil) before = life(ben) world:run(1) s:hear(ann, "strike") world:run(0.5)
	check("empty hands strike nothing", life(ben) == before)

	-- the defeat
	table.clear(defeats)
	arrive({ [ben] = Vector3.new(0, 3, -6) })
	Damage.hit(ben, 40, cid, "stone") Damage.hit(ben, 30, ann, "sword")
	check("traps and nonsense", Damage.hit(ben, 5, nil, "lava") and not Damage.hit(ben, NAN, ann, "x") and not Damage.hit(ben, -5, ann, "x") and not Damage.hit(ben, math.huge, ann, "x") and not Damage.hit(ben, 5, ben, "x") and life(ben) == 25)
	ben.Character.Humanoid:TakeDamage(1000) -- he jumps to his death
	world:run(0.1)
	check("who hit last gets the defeat, also when the other one jumps; the first one helped", #defeats == 1 and defeats[1].by == ann and defeats[1].how == "sword" and #defeats[1].helpers == 1 and defeats[1].helpers[1] == cid)
	check("a dead one cannot be hurt again", not Damage.hit(ben, 5, ann, "sword") and #defeats == 1)
	Combat.hold(ben, "sword") world:run(1) before = life(ann) ben.Character:PivotTo(CFrame.new(0, 3, 4)) face(ben, Vector3.new(0, 3, 0))
	s:hear(ben, "strike") world:run(0.5)
	check("a dead one does not strike", life(ann) == before)
	s:appear(ben, Vector3.new(0, 3, -6)) world:run(0.1)
	check("who attacks gives his protection away", Damage.protected(ben) and Damage.hit(ann, 1, ben, "sword") and not Damage.protected(ben))
	Damage.open(false)
	check("in peace nobody is hurt", not Damage.hit(ann, 1, ben, "sword"))
	Damage.open(true)

	-- everything a cheater may send
	arrive({ [ann] = Vector3.new(0, 3, 0) }) Combat.hold(cid, "rifle") world:run(1)
	before = life(ann)
	local sent = 0
	for _, message in if planted then {} else Net.describe() do
		if message.from == "client" then
			for _, values in Forge.wrong(message, function() return ann end) do
				sent += 1
				s:hear(cid, message.name, table.unpack(values, 1, values.n))
				if sent % 4 == 0 then world:run(0.3) end
			end
		end
	end
	check(`{sent} forged messages hurt nobody and break nothing`, (planted or sent > 30) and life(ann) == before and s:loud("error") == "")
	s:leave(ben) s:leave(ann)
	world:run(1)
	check("leaving in the middle breaks nothing", s:loud("error") == "")
	s:die()
end, {
	{ "a direction without length hits everybody", "HitTest", "if not HitTest.good(direction) then\n\t\treturn nil\n\tend\n\tlocal from", "local from" },
	{ "the last box counts, not the nearest", "HitTest", "if best then best.at else reach, box.frame", "reach, box.frame" },
	{ "no pause between shots", "FireControl", "elseif now < mine.next[id] then", "elseif false then" },
	{ "changing the weapon makes it ready", "FireControl", "mine.next[id] = math.max(mine.next[id] or 0, now + (weapons[id].draw or DRAW))", "mine.next[id] = now + (weapons[id].draw or DRAW)" },
	{ "ammunition never ends", "FireControl", "mine.shots[id] -= 1", "" },
	{ "asking again shortens the reload", "FireControl", "mine.full = mine.full or now + weapon.reload :: number", "mine.full = if mine.full then now else now + weapon.reload :: number" },
	{ "nobody looks back in time", "History", "return math.clamp(clicked - ping / 2 - DRAWN, now - math.min(LONGEST, ping + DRAWN + 0.05), now)", "return now" },
	{ "the click time is believed", "History", "now - math.min(LONGEST, ping + DRAWN + 0.05), now)", "now - 100, now)" },
	{ "half of the way is forgotten", "History", "clicked - ping / 2 - DRAWN", "clicked - DRAWN" },
	{ "shots go through walls", "Combat", "if hit and not blocked(origin, origin + way * hit.at) then", "if hit then" },
	{ "the same shot twice", "Combat", "or number <= (lastShot[player] or 0) then", "then" },
	{ "shots count outside the round", "Combat", "(not settings.allowed or settings.allowed(player))", "true" },
	{ "friends are hurt", "Damage", "(options.friends and options.friends(victim, by))", "false" },
	{ "nobody is protected after arriving", "Damage", "if not open or Damage.protected(victim) or", "if not open or" },
	{ "the defeat goes to nobody", "Damage", "record.by, record.how, record.at = by, how, os.clock()", "record.at = 0" },
	{ "a sword reaches behind the back", "Combat", "local front = root * CFrame.new(0, 0, -size.Z / 2)", "local front = root" },
})

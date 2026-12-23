--!nonstrict
-- Abilities decided by the server: the sign for others before the blow, who is hit, what it costs, and everything a cheater may send.
local Lab = require("./lab")
local Forge = require("./lab/forge")
local Things = require("./lab/things")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame
local KIT = "@game/ServerScriptService/Kit/"
local WALKERS = { walker = { life = 50, speed = 6, size = Vector3.new(2, 4, 2) } }
local CARDS = {
	slam = { name = "Slam", button = "SLAM", against = "enemies", time = { tell = 0.35, active = 0.1, rest = 0.4, again = 0 }, shape = { kind = "ring", reach = 9 }, does = { { what = "sit", seconds = 1.2 } } },
	throw = { name = "Throw", button = "Throw", against = "both", time = { hold = { least = 0.3, most = 1, over = "wait", tap = false }, tell = 0.6, active = 0, rest = 0.5, again = 2 }, shape = { kind = "cone", reach = 12, angle = 60 } },
	guard = { name = "Guard", button = "Guard", against = "nobody", time = { tell = 0, active = 3, ["until"] = "let go", rest = 0.3, again = 0 } },
	kick = { name = "Kick", against = "players", time = { tell = 1.2, active = 0.1, rest = 1.8, again = 2 }, shape = { kind = "cone", reach = 9, angle = 100 } },
}

Lab.suite("abilities", function(check, planted)
	local world = Lab.world({ frame = 1 / 60 })
	local s = world:server()
	local Abilities, Waves, Damage, Combat = s.require(KIT .. "Abilities"), s.require(KIT .. "Waves"), s.require(KIT .. "Damage"), s.require(KIT .. "Combat")
	local PlayerStates = s.require(KIT .. "PlayerStates")
	local Path, Net = s.require("@game/ReplicatedStorage/Kit/Path"), s.require("@game/ReplicatedStorage/Kit/Net")
	local Messages = Net.define({ strike = { from = "client", rate = 6 } })
	Damage.start({ protect = 0 })
	Waves.start(WALKERS, { ways = { main = Path.new({ Vector3.new(-60, 0, -6), Vector3.new(60, 0, -6) }) }, waves = { { { kind = "walker", count = 1, every = 1 } } }, pause = 1e6 })
	Combat.start({ messages = Messages, weapons = { stick = { every = 0.6, damage = 10, box = Vector3.new(6, 6, 8), delay = 0.5 } } })
	local has, oil, done, kicked, seen, over = {}, 3, {}, {}, {}, 0
	check("a deed without a card stops the start", not pcall(Abilities.start, { cards = CARDS, deeds = { fly = {} } }))
	Abilities.start({ cards = CARDS, enemies = { Waves }, deeds = {
		slam = { may = function(player) return has[player] == true, "You carry nothing" end, go = function(player, event)
			table.insert(done, { player = player, hits = event.hits, at = event.at, tap = event.tap, frame = event.frame })
			for _, one in event.hits do Waves.pace(one.id, 0, event.card.does[1].seconds) end
		end },
		throw = { pay = function() oil -= 1 return oil >= 0 end, go = function(player, event) table.insert(done, { player = player, hits = event.hits }) end },
		guard = { over = function() over += 1 end },
		kick = { go = function(one, event) table.insert(kicked, { one = one, hits = event.hits }) for _, player in event.hits do PlayerStates.put(player, "sits", 3) end end },
	} })
	Abilities.watch(function(who, event) table.insert(seen, { who = who, name = event.name, id = event.id, why = event.why }) end)
	local ann, ben, cid = s:join(1, "Ann", { place = Vector3.new(0, 3, 0) }), s:join(2, "Ben", { place = Vector3.new(20, 3, 20) }), s:join(3, "Cid", { place = Vector3.new(500, 3, 0) })
	local dan = s:join(4, "Dan", { place = Vector3.new(4, 3, 10) })
	for _, player in { ann, ben, cid } do s:hear(player, "kitSignsWanted") end
	world:run(0.2)
	local function clear() table.clear(s.sent) table.clear(done) table.clear(seen) end
	local function signs(player, what)
		local list = {}
		for _, args in s:got(player, "kitSign") do if not what or args[1].what == what then table.insert(list, args[1]) end end
		return list
	end
	local function tap(player, id, held)
		s:hear(player, "kitAbility", id, true) world:run(held or 0.05) s:hear(player, "kitAbility", id, false)
	end
	Waves.begin()

	-- without the thing
	tap(ann, "slam") world:run(1)
	check("without the thing nothing happens, and he hears why", #done == 0 and #signs(ann, "no") == 1 and signs(ann, "no")[1].why == "You carry nothing" and #signs(ben) == 0)

	-- rightly
	clear() has[ann] = true
	local near, far = Waves.add("walker", "main"), Waves.add("walker", "main")
	Waves.push(near.id, -54) Waves.push(far.id, -30) world:run(0.3)
	local walked = near.place
	local began = world.clock.now
	s:hear(ann, "kitAbility", "slam", true) world:run(0.1)
	check("the second player gets the sign before the blow", #signs(ben, "sign") == 1 and signs(ben, "sign")[1].who == ann and #done == 0 and #signs(ben, "go") == 0)
	check("he who does it drew it himself, and who is far away gets nothing", #signs(ann, "sign") == 0 and #signs(cid) == 0)
	check("a device that cannot show signs gets none", #signs(dan) == 0)
	world:run(0.35)
	check("then it lands on who stands in the ring", #done == 1 and #done[1].hits == 1 and done[1].hits[1] == near and #signs(ben, "go") == 1 and signs(ben, "go")[1].count == 1)
	check("at the true time", math.abs(done[1].at - signs(ben, "sign")[1].at - 0.35) < 1e-6)
	local there = near.place world:run(1)
	check("he sits, the other one walks on", (near.place - there).Magnitude < 0.8 and (far.place - there).Magnitude > 5 and walked ~= nil)

	-- too early
	clear()
	s:hear(ann, "kitAbility", "slam", true) world:run(0.55) s:hear(ann, "kitAbility", "slam", true) world:run(0.2)
	check("too early is refused with a word", #done == 1 and #signs(ann, "no") == 1 and signs(ann, "no")[1].why == "busy")
	world:run(1) clear()
	s:hear(ann, "kitAbility", "slam", true) world:run(0.78) s:hear(ann, "kitAbility", "slam", true) world:run(1)
	check("a moment too early comes by itself", #done == 2 and #signs(ann, "no") == 0)
	-- the thing is gone in the middle
	clear()
	s:hear(ann, "kitAbility", "slam", true) world:run(0.2) has[ann] = false world:run(1)
	check("what he needs is gone before it lands: nothing, and all hear it", #done == 0 and #signs(ben, "off") == 1 and #signs(ann, "off") == 1)
	has[ann] = true

	-- hold, cone, players
	clear() Waves.hurt(near.id, 1e6) Waves.hurt(far.id, 1e6)
	ben.Character:PivotTo(CFrame.new(0, 3, -10)) dan.Character:PivotTo(CFrame.new(0, 3, 8)) world:run(0.2)
	s:hear(ann, "kitAbility", "throw", true) world:run(0.2)
	check("others see that he raises his arm", #signs(ben, "hold") == 1 and #signs(ben, "sign") == 0)
	s:hear(ann, "kitAbility", "throw", false) world:run(1)
	check("let go too early: nothing, nothing is paid", #done == 0 and oil == 3 and #signs(ben, "off") == 1)
	tap(ann, "throw", 0.35) world:run(1)
	check("held long enough it meets who stands in front", #done == 1 and #done[1].hits == 1 and done[1].hits[1] == ben and oil == 2)
	tap(ann, "throw", 0.35) world:run(1)
	check("it needs its two seconds", #done == 1 and oil == 2)
	local wall = Things.new(s, "Part")
	wall.Name, wall.Size, wall.CFrame, wall.Parent = "Wall", Vector3.new(20, 20, 1), CFrame.new(0, 5, -5), s:service("Workspace")
	world:run(2) tap(ann, "throw", 0.35) world:run(1)
	check("a wall protects a player", #done == 2 and #done[2].hits == 0 and oil == 1)
	wall:Destroy()
	oil = 0 clear() world:run(3) tap(ann, "throw", 0.35) world:run(1)
	check("who cannot pay does nothing", #done == 0 and #signs(ann, "off") == 1 and signs(ann, "off")[1].why == "price")
	-- something that lasts
	clear() over = 0
	s:hear(ann, "kitAbility", "guard", true) world:run(0.5)
	local late = s:join(5, "Eve", { place = Vector3.new(8, 3, 0) })
	world:run(0.1) s:hear(late, "kitSignsWanted") world:run(0.1)
	check("who comes in the middle sees what lasts", #signs(late, "go") == 1 and signs(late, "go")[1].id == "guard" and Abilities.phase(ann) == "active")
	s:hear(ann, "kitAbility", "guard", false) world:run(0.1)
	check("it ends when he lets go", over == 1 and #signs(ben, "over") == 1)
	world:run(1) s:hear(ann, "kitAbility", "guard", true) world:run(5)
	check("and by itself at its end", over == 2)

	-- enemies
	clear()
	local mule = Waves.add("walker", "main")
	Waves.push(mule.id, -60) world:run(0.3) Waves.pace(mule.id, 0, 100) world:run(0.1)
	ben.Character:PivotTo(CFrame.new(mule.place + Vector3.new(6, 3, 0))) world:run(0.6)
	check("an enemy uses the same card", Abilities.foe(mule, "kick") and not Abilities.foe(mule, "kick"))
	world:run(0.1)
	local sign = signs(ben, "sign")[1]
	check("the players see its sign, with number, list and the place of the mark", sign and sign.who == mule.id and sign.list == "walkers" and (sign.frame.Position - mule.place).Magnitude < 0.1)
	check("nobody can press what belongs to an enemy", (function() tap(ann, "kick") world:run(0.1) return Abilities.phase(ann) == "ready" end)())
	world:run(1.3)
	check("it lands on who is still there", #kicked == 1 and #kicked[1].hits == 1 and kicked[1].hits[1] == ben and PlayerStates.is(ben, "sits"))
	check("he who sits cannot walk, and all devices know until when", ben.Character.Humanoid.WalkSpeed == 0 and ben:GetAttribute("State_sits") ~= nil)
	has[ben] = true clear() tap(ben, "slam") world:run(0.5)
	check("nor use an ability", #done == 0 and signs(ben, "no")[1].why == "later")
	world:run(3)
	check("then he walks again", ben.Character.Humanoid.WalkSpeed == s:service("StarterPlayer").CharacterWalkSpeed and ben:GetAttribute("State_sits") == nil)
	Waves.pace(mule.id, 0, 100) world:run(2.5)
	table.clear(kicked) Abilities.foe(mule, "kick") world:run(0.5)
	ben.Character:PivotTo(CFrame.new(mule.place + Vector3.new(-6, 3, 0))) world:run(1.5)
	check("who left the mark in time is not hit", #kicked == 1 and #kicked[1].hits == 0)
	world:run(6) table.clear(kicked) Abilities.foe(mule, "kick") world:run(0.5)
	check("a hit breaks its sign", Abilities.stop(mule, "slam"))
	world:run(5) Abilities.foe(mule, "kick") world:run(0.3) Waves.hurt(mule.id, 1e6) world:run(3)
	check("a defeated one does not strike any more", #kicked == 0)

	-- blows of Combat
	clear() Combat.hold(ann, "stick") world:run(1) table.clear(s.sent)
	dan.Character:PivotTo(CFrame.new(0, 3, -4)) ben.Character:PivotTo(CFrame.new(10, 3, 0)) world:run(0.1)
	local life = dan.Character.Humanoid.Health
	s:hear(ann, "strike") world:run(0.1)
	check("everybody near sees a blow before it lands", #signs(ben, "swing") == 1 and signs(ben, "swing")[1].who == ann and dan.Character.Humanoid.Health == life and signs(ben, "swing")[1].at > s:service("Workspace"):GetServerTimeNow() + 0.3 and #signs(ann, "swing") == 0)
	world:run(0.6)
	check("then it lands", dan.Character.Humanoid.Health == life - 10)
	life = dan.Character.Humanoid.Health
	world:run(1) s:hear(ann, "strike") world:run(0.2) PlayerStates.put(ann, "sits", 1) world:run(1)
	check("who is stopped in the middle strikes nothing", dan.Character.Humanoid.Health == life)

	-- better shoes
	PlayerStates.speed(cid, 24) PlayerStates.put(cid, "slower", 1, 0.5) PlayerStates.put(cid, "slower", 1, 0.5)
	local slow = cid.Character.Humanoid.WalkSpeed
	world:run(1.2) local fast = cid.Character.Humanoid.WalkSpeed
	s:appear(cid, Vector3.new(500, 3, 0)) world:run(0.1)
	check("a speed of his own stays, also in a new body", slow == 12 and fast == 24 and cid.Character.Humanoid.WalkSpeed == 24)

	-- everything a cheater may send
	world:run(3) clear() has[ben] = false
	for _ = 1, 100 do s:hear(ben, "kitAbility", "slam", true) end world:run(0.5)
	check("a hundred wishes without the thing: nothing", #done == 0)
	has[ben] = true clear() began = world.clock.now
	for step = 1, 100 do s:hear(ben, "kitAbility", "slam", step % 3 ~= 0) if step % 5 == 0 then world:run(0.1) end end
	world:run(1)
	local most = math.floor((world.clock.now - began) / 0.75) + 1
	check(`a hundred wishes with it: no more than the clock allows ({#done} of {most})`, #done >= 1 and #done <= most)
	clear() world:run(1)
	local sent = 0
	for _, message in if planted then {} else Net.describe() do
		if message.from == "client" then
			for _, values in Forge.wrong(message, function() return ann end) do
				sent += 1
				s:hear(ben, message.name, table.unpack(values, 1, values.n))
				if sent % 4 == 0 then world:run(0.4) end
			end
		end
	end
	s:hear(ben, "kitAbility", "kick", true) s:hear(ben, "kitAbility", "nothing_like_this", true) world:run(1)
	check(`{sent} forged messages change nothing`, (planted or sent > 15) and #done == 0 and s:loud("error") == "")
	-- leaving and falling in the middle
	clear() s:hear(ben, "kitAbility", "slam", true) world:run(0.1) ben.Character.Humanoid.Health = 0 world:run(1)
	check("who falls in the middle does nothing", #done == 0)
	s:hear(ann, "kitAbility", "slam", true) world:run(0.1) s:leave(ann) world:run(1)
	check("who leaves in the middle leaves nothing behind", #done == 0 and s:loud("error") == "")
	s:die()
end, {
	{ "nobody sees the sign", "Abilities", "Signs.near(frame.Position, row, if own then who else nil)", "if row.what ~= \"sign\" then Signs.near(frame.Position, row, if own then who else nil) end" },
	{ "a blow of Combat has no sign", "Combat", "Signs.near(at, { what = \"swing\"", "Signs.near(at + Vector3.new(1e4, 0, 0), { what = \"swing\"" },
	{ "nobody is asked whether he may", "Abilities", "return ok == true, if type(why) == \"string\" then why else \"later\"", "return true, \"\"" },
	{ "what he may is asked only at the press", "Abilities", "if ok and isPlayer(who) then\n\t\t\tok, why = may(who, one.id)", "if ok and isPlayer(who) then" },
	{ "it costs nothing", "Abilities", "if ok and deed.pay then", "if false then" },
	{ "walls protect nobody", "Abilities", "and (card.shape.through or not Walls.between(frame.Position, place.Position))", "" },
	{ "players press what belongs to enemies", "Abilities", "if not card or (card.button or \"\") == \"\" or not settings.deeds[id] then", "if not card or not settings.deeds[id] then" },
	{ "the blow of an enemy follows it", "Abilities", "frame = use.frame or frame\n", "frame = CFrame.new(0, 0, 0)\n" },
	{ "a defeated enemy strikes on", "Abilities", "elseif who.owner and who.owner.get(who.id) ~= who then", "elseif false then" },
	{ "who sits can do everything", "Abilities", "PlayerStates.is(player, \"sits\") or ", "" },
	{ "who sits strikes with the stick", "Combat", "and not PlayerStates.is(player, \"sits\") ", "" },
	{ "who sits, sits for ever", "PlayerStates", "change[player] = states:next(player, now)", "change[player] = math.huge" },
	{ "who comes late sees nothing", "Signs", "Signs.to(player, one.row)", "" },
	{ "signs go to the whole world", "Signs", "(character:GetPivot().Position - place).Magnitude <= AbilityWire.SEEN", "true" },
})

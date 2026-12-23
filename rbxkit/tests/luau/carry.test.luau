--!nonstrict
-- Things on a back: where they may stand and why not, lift, set down, hand on, two straps, and that a thing is never lost.
local Lab = require("./lab")
local Things = require("./lab/things")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame
local KIT = "@game/ServerScriptService/Kit/"

Lab.suite("carry", function(check, planted)
	local world = Lab.world({ frame = 1 / 60 })
	local s = world:server()
	local workspace = s:service("Workspace")
	workspace.FallenPartsDestroyHeight = -500
	local Carry, PlayerStates = s.require(KIT .. "Carry"), s.require(KIT .. "PlayerStates")
	local PlaceRules, Path = s.require("@game/ReplicatedStorage/Kit/PlaceRules"), s.require("@game/ReplicatedStorage/Kit/Path")
	local function part(name, size, at, parent)
		local made = Things.new(s, "Part")
		made.Name, made.Size, made.CFrame, made.Anchored, made.Parent = name, size, CFrame.new(at), true, parent or workspace
		return made
	end
	part("Ground", Vector3.new(200, 2, 200), Vector3.new(0, -1, 0))
	part("Step", Vector3.new(10, 6, 10), Vector3.new(-60, 3, -60))
	local function tower(kind, at, tagged)
		local model = Things.new(s, "Model")
		model.Name = "Tower"
		part("Foot", Vector3.new(4, 1, 4), at + Vector3.new(0, 0.5, 0), model)
		part("Wall", Vector3.new(4, 7, 4), at + Vector3.new(0, 4.5, 0), model)
		model.PrimaryPart = model:FindFirstChild("Foot")
		model.WorldPivot = CFrame.new(at)
		if tagged then
			model:SetAttribute("Kind", kind)
			model:AddTag("Carry")
		end
		model.Parent = workspace
		return model
	end

	-- where it may stand
	local road = Path.new({ Vector3.new(-90, 0, 30), Vector3.new(90, 0, 30) })
	local rules = {
		ground = PlaceRules.look(workspace, function() return {} end), ways = { road }, beside = 6, land = { x = 0, z = 0, wide = 180, deep = 180 }, water = -5,
		closed = { { x = 20, z = -20, reach = 8, say = "Not in front of the shelf" }, { x = -20, z = -20, wide = 10, deep = 20, turn = 90 } },
		others = function() return { { who = "a", place = Vector3.new(40, 0, 0), foot = 2 } } end,
	}
	local function why(x, z, except) local ok, word = PlaceRules.fits(rules, Vector3.new(x, 3, z), 2, except) return if ok then "yes" else word end
	check("free ground is good, and the place comes back on the ground", why(0, 0) == "yes" and select(3, PlaceRules.fits(rules, Vector3.new(0, 3, 0), 2)) == Vector3.new(0, 0, 0))
	check("not on the road, but beside it", why(0, 24) == "road" and why(0, 21) == "yes")
	check("not in a closed place, round or turned", why(14, -20) == "Not in front of the shelf" and why(-11, -20) == "closed" and why(-20, -12) == "yes")
	check("not in one another, except in oneself", why(43, 0) == "full" and why(45, 0) == "yes" and why(43, 0, "a") == "yes")
	check("not over the edge of the world", why(89, 0) == "edge" and PlaceRules.fits(rules, Vector3.new(0 / 0, 0, 0), 2) == false)
	check("not half on a step", why(-55, -60) == "steep" and why(-60, -60) == "yes")
	rules.land = nil
	check("not where nothing is", why(150, 0) == "ground")
	rules.water = 1
	check("not in the water", why(0, 0) == "water")
	rules.water = -5
	check("the reasons are sentences", PlaceRules.say(rules, "road") == "It would stand on the road." and PlaceRules.say(rules, "Not in front of the shelf") == "Not in front of the shelf")
	local ok, _, at = PlaceRules.near(rules, Vector3.new(0, 3, 26), 2, 8)
	check("the nearest good place beside the road", ok and math.abs(at.Z - 22) < 1.1 and why(at.X, at.Z) == "yes")
	check("too far is too far", not PlaceRules.near(rules, Vector3.new(20, 3, -20), 2, 5))

	-- lift and set down
	local puts, lifts, mine = {}, {}, true
	local small, big = tower("nail", Vector3.new(0, 0, -4), true), tower("bell", Vector3.new(-30, 0, 0))
	Carry.start({
		things = { nail = { foot = 2, pace = 0.75 }, bell = { foot = 2, pace = 0.6, straps = 2 } },
		rules = { ways = { road }, beside = 6, water = -5, closed = { { x = 20, z = -20, reach = 8, say = "Not in front of the shelf" } } },
		put = function(thing, player, how) table.insert(puts, { thing = thing, player = player, how = how }) end,
		lifted = function(thing, player) table.insert(lifts, { thing = thing, player = player }) end,
		may = function() return mine, "This one is asleep" end,
	})
	local ann, ben = s:join(1, "Ann", { place = Vector3.new(0, 3, 0) }), s:join(2, "Ben", { place = Vector3.new(60, 3, 0) })
	world:run(0.2)
	local nail
	for _, thing in Carry.all() do nail = thing end
	check("a model with the tag is known", nail and nail.kind == "nail" and nail.model == small)
	local bell = Carry.add(big, "bell")
	check("and one that was made by a script, once", bell and Carry.add(big, "bell") == bell and Carry.add(tower("x", Vector3.new(80, 0, 80)), "wizard") == nil)
	local fast = ann.Character.Humanoid.WalkSpeed
	check("from far away nobody lifts", not Carry.lift(ben) and Carry.holds(ben) == nil)
	mine = false
	check("the game may say no", select(2, Carry.lift(ann)) == "This one is asleep")
	mine = true
	check("lifted", Carry.lift(ann) and Carry.holds(ann) == nail and ann:GetAttribute("Carries") == "nail" and small:GetAttribute("CarriedBy") == "Ann" and nail.up and not small.Foot.Anchored and not small.Foot.CanCollide)
	world:run(0.1)
	check("the carrier is slower, and the game hears of it", ann.Character.Humanoid.WalkSpeed == s:service("StarterPlayer").CharacterWalkSpeed * 0.75 and #lifts == 1 and fast ~= ann.Character.Humanoid.WalkSpeed)
	check("one back, one tower", select(2, Carry.lift(ann)) == "Your back is full.")
	check("what is carried cannot be taken, and does not shoot", (function() ben.Character:PivotTo(CFrame.new(1, 3, 0)) world:run(0.1) return not Carry.lift(ben) and not Carry.ready(nail) end)())
	local function walk(player, x, z, y) player.Character:PivotTo(CFrame.new(x, y or 3, z)) world:run(0.4) end
	walk(ann, 20, -14)
	check("not here, and it stays on the back", select(2, Carry.put(ann)) == "Not in front of the shelf" and Carry.holds(ann) == nail)
	walk(ann, 10, 24)
	local done, _, put = Carry.put(ann)
	world:run(0.1)
	local stands = nail.model:GetPivot().Position
	check("set down beside the road", done and put == nail and not nail.up and small.Foot.Anchored and small.Foot.CanCollide and road:near(stands) and select(2, road:near(stands)) >= 8 and math.abs(stands.Y) < 1e-6)
	check("the back is free again, and he is as fast as before", Carry.holds(ann) == nil and ann:GetAttribute("Carries") == nil and small:GetAttribute("CarriedBy") == nil and ann.Character.Humanoid.WalkSpeed == s:service("StarterPlayer").CharacterWalkSpeed and #puts == 1 and puts[1].how == "put")
	check("nothing can be set down by who carries nothing", select(2, Carry.put(ann)) == "You carry nothing.")
	Carry.busy(nail, 2.5) world:run(1)
	local crooked = Carry.ready(nail)
	Carry.busy(nail, 0.1) world:run(1) local still = Carry.ready(nail) world:run(0.6)
	check("a crooked one is ready when it stands again, not before", not crooked and not still and Carry.ready(nail) and small:GetAttribute("LeansUntil") ~= nil)

	-- from back to back
	walk(ann, stands.X, stands.Z - 3) Carry.lift(ann)
	check("nobody takes it from afar", select(2, Carry.give(ann, ben)) == "Nobody stands near enough." or (function() walk(ben, 90, 0) return not Carry.give(ann, ben) end)())
	walk(ben, stands.X + 3, stands.Z - 3)
	check("handed on", Carry.give(ann, ben) and Carry.holds(ben) == nail and Carry.holds(ann) == nil and ben:GetAttribute("Carries") == "nail" and nail.weld.Part0 == ben.Character.HumanoidRootPart)
	world:run(0.5)
	check("and it stays there", Carry.holds(ben) == nail and ann.Character.Humanoid.WalkSpeed > ben.Character.Humanoid.WalkSpeed)

	-- never lost
	local count = 0
	local function safe(what, x, z)
		world:run(0.3)
		local model = nail.model
		local place = model:GetPivot().Position
		count += 1
		check(`{what}: it stands again where the ground was good`, not nail.up and #nail.holders == 0 and model.Parent == workspace and model.PrimaryPart and model.PrimaryPart.Anchored and math.abs(place.X - x) < 1.5 and math.abs(place.Z - z) < 1.5 and math.abs(place.Y) < 0.01 and puts[#puts].how == "saved")
	end
	walk(ben, 50, 0) ben.Character.Humanoid.Health = 0
	safe("the carrier falls", 50, 0)
	s:appear(ben, Vector3.new(50, 3, 3)) world:run(0.2)
	check("a new body carries nothing and walks fast", Carry.holds(ben) == nil and ben.Character.Humanoid.WalkSpeed == s:service("StarterPlayer").CharacterWalkSpeed)
	Carry.lift(ben) walk(ben, 40, -40) walk(ben, 40, -60, -8)
	safe("he walks into the water", 40, -40)
	walk(ben, 40, -43) Carry.lift(ben) walk(ben, 30, -50) Carry.rules().water = nil walk(ben, 300, 0, -470)
	safe("he falls out of the world", 30, -50)
	Carry.rules().water = -5
	walk(ben, 30, -53) Carry.lift(ben) walk(ben, 20, -60) s:appear(ben, Vector3.new(0, 3, 60))
	safe("he gets a new body", 20, -60)
	walk(ben, 20, -63) Carry.lift(ben) walk(ben, 10, -60) nail.model:Destroy()
	safe("a cheater throws it out of the world", 10, -60)
	check("the new one can be found and lifted like the old one", (function() walk(ben, 10, -63) return nail.model:HasTag("Carry") and #nail.model:GetChildren() >= 2 and Carry.lift(ben) end)())
	walk(ben, 0, -70) s:leave(ben)
	safe("he leaves the game", 0, -70)

	-- two straps
	local cid = s:join(3, "Cid", { place = Vector3.new(-33, 3, 3) })
	walk(ann, -27, 3) walk(cid, -33, 3)
	check("one strap in the hand: it does not move yet", Carry.lift(ann) and not bell.up and big:GetAttribute("Straps") == 1 and big.Foot.Anchored)
	walk(ann, -27, 25)
	check("who walks away lets go of the strap", Carry.holds(ann) == nil and big:GetAttribute("CarriedBy") == nil)
	walk(ann, -27, 3) Carry.lift(ann)
	check("with the second one it goes up", Carry.lift(cid) and bell.up and Carry.holds(cid) == bell and big:GetAttribute("Straps") == 0 and cid.Character.Humanoid.WalkSpeed == s:service("StarterPlayer").CharacterWalkSpeed * 0.6)
	walk(ann, -40, 0) walk(cid, -44, 0)
	check("they walk together", bell.up and Carry.holds(ann) == bell)
	walk(cid, -70, 0) world:run(0.2)
	check("one lets go, and it stands", not bell.up and Carry.holds(ann) == nil and Carry.holds(cid) == nil and big.Foot.Anchored and math.abs(bell.model:GetPivot().Position.X + 40) < 2)
	Carry.home() world:run(0.2)
	check("for a new round all stand where they began", (nail.model:GetPivot().Position - Vector3.new(0, 0, -4)).Magnitude < 1e-3 and (bell.model:GetPivot().Position - Vector3.new(-30, 0, 0)).Magnitude < 1e-3)
	check("no error on the way", s:loud("error") == "")
	s:die()
end, {
	{ "a road is no hindrance", "PlaceRules", "if beside < (rules.beside or 6) + foot then", "if false then" },
	{ "it may stand half on a step", "PlaceRules", "> foot * 2 * (rules.steep or 0.5) then", "> 1e9 then" },
	{ "it stands in others", "PlaceRules", "if other.who ~= except and ", "if false and " },
	{ "from everywhere one can lift", "Carry", "far <= (settings.reach or 5)", "true" },
	{ "two on one back", "Carry", "if held[player] then\n\t\treturn false, \"Your back is full.\"\n\tend", "" },
	{ "a lost one is only forgotten", "Carry", "settle(thing, thing.good, \"saved\", player)\n\telse", "loose(thing, player)\n\telse" },
	{ "the water swallows it", "Carry", "place.Y < (rules.water or -math.huge)", "false" },
	{ "the void swallows it", "Carry", "place.Y < workspace.FallenPartsDestroyHeight + 40 or ", "" },
	{ "a destroyed one is gone", "Carry", "if not whole then", "if false then" },
	{ "a new body leaves it hanging in the air", "Carry", "thing.weld.Part0 ~= root or thing.model.Parent == nil then", "thing.model.Parent == nil then" },
	{ "the last good place is forgotten", "Carry", "thing.good = CFrame.lookAlong(at, thing.good.LookVector)", "" },
	{ "one is enough for two straps", "Carry", "if #thing.holders >= thing.straps then", "if true then" },
	{ "one may run away with the strap", "Carry", "if (place - Carry.place(thing)).Magnitude > SLIPS + thing.foot then", "if false then" },
	{ "he stays slow for ever", "Carry", "PlayerStates.clear(player, \"loaded\")", "" },
	{ "a crooked one shoots", "Carry", "return not thing.up and workspace:GetServerTimeNow() >= thing.till", "return not thing.up" },
	{ "it goes through the hands of somebody far away", "Carry", "(from.CFrame.Position - to.CFrame.Position).Magnitude > SLIPS then", "false then" },
})

--!nonstrict
-- Every ready arrangement alone in an empty world: a whole place with ground, start, landmark, cameras and horizon, and nothing to repair.
local fs = require("@lune/fs")
local Lib = require("./world-lib")
local World = Lib.World
local Play = require("../../world/plans/play")
local HOME = { plaza = "sunny", ["main-street"] = "hearth", village = "hearth", harbour = "island", camp = "lantern", farm = "island", ["city-corner"] = "neon", ["station-ring"] = "orbit", arena = "sunny", stage = "neon", ["obby-tower"] = "sunny", ["keep-square"] = "hearth", ["night-lane"] = "neon", ["orbit-garden"] = "orbit" }

Lib.suite("world-plans", function(check)
	local plans = World.plans()
	check(`there are {#plans} plans`, #plans >= 10)
	for _, plan in plans do
		local style = HOME[plan.id]
		check(`{plan.id} has a home style in this test and says what it is`, style ~= nil and #plan.say > 20)
		local begun = os.clock()
		local w = World.new({ style = style or "sunny", seed = 12 })
		w:compose(plan.id)
		local took = os.clock() - begun
		w:mood(w.light and w.lightId or w.style.moods[1])
		local rows, bad = w:check(), {}
		for _, row in rows do
			if row.state == "bad" then
				table.insert(bad, row.say)
			end
		end
		check(`{plan.id}: nothing to repair {table.concat(bad, " ")}`, #bad == 0)
		local parts = 0
		for _, item in w.root:GetDescendants() do
			parts += if item:IsA("BasePart") then 1 else 0
		end
		check(`{plan.id}: start, landmark, {#w.views} cameras, {parts} parts in {string.format("%.2f", took)} s`, w.start ~= nil and w.landmark ~= nil and #w.views >= 3 and parts > 500 and parts < 7000)
	end

	-- in a world that has its ground already nothing is made twice
	local w = World.new({ style = "hearth", seed = 2 })
	w:land({ size = { 700, 700 }, shapes = { { "hills", high = 2 } } })
	w:spawn({ x = 200, z = 200 })
	w:compose("plaza", { x = -100, z = 60, turn = 40, views = false })
	w:compose("farm", { x = 170, z = -120, turn = -70, views = false })
	local backdrops, starts = 0, 0
	for _, item in w.items do
		backdrops += if item.folder == "Ground" and item.air then 1 else 0
	end
	for _, mark in w.folders.Marks:GetChildren() do
		starts += if mark:HasTag("Spawn") then 1 else 0
	end
	check("two plans share one world: one start, no second ground, no second horizon", backdrops == 0 and starts == 1 and #w.views == 0)
	local far, count = 0, 0
	for _, item in w.items do
		if item.id == "clock-tower" then
			far = math.abs(item.x + 100) + math.abs(item.z - 60)
			count += 1
		end
	end
	check("a plan stands where it was told to stand, also turned", count == 1 and far < 6)

	-- the tower: every jump can be done by a careful body
	local tower = World.new({ style = "sunny", seed = 5 })
	local jumps = tower:compose("obby-tower", { steps = 30 }).jumps
	local worst = 1
	for i = 1, #jumps - 1 do
		local a, b = jumps[i], jumps[i + 1]
		if a.kind ~= "bounce" then
			local gap = math.sqrt((a.x - b.x) ^ 2 + (a.z - b.z) ^ 2) - a.s / 2 - b.s / 2
			worst = math.min(worst, 1 - gap / Play.reach.make(b.y - a.y))
		end
	end
	check(string.format("%d jumps, the hardest keeps %.0f percent in reserve", #jumps - 1, worst * 100), #jumps == 30 and worst > 0.12)

	-- the same seed gives the same file, byte for byte
	Lib.folder(function(path)
		for _, name in { "a", "b" } do
			local one = World.new({ style = "lantern", seed = 9 })
			one:compose("camp", { tents = 2 })
			one:save({ to = `{path}/{name}`, quiet = true, check = false })
		end
		check("same seed, same world, same bytes", fs.readFile(path .. "/a/World.rbxm") == fs.readFile(path .. "/b/World.rbxm") and fs.readFile(path .. "/a/Terrain.rbxm") == fs.readFile(path .. "/b/Terrain.rbxm"))
		check("light is written too", string.find(fs.readFile(path .. "/a/light.json"), "lantern-night", 1, true) ~= nil)
	end)
end)

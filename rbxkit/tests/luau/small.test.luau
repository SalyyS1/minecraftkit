--!nonstrict
-- The small parts: the start in a written order, the log, platforms that move by the clock, the line of a shot, tables of
-- content with holes, and the head line of every module of the core.
local fs = require("@lune/fs")
local Lab = require("./lab")
local Things = require("./lab/things")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame
local KIT = "@game/ServerScriptService/Kit/"

Lab.suite("small", function(check, planted)
	local world = Lab.world({ frame = 1 / 60 })
	local s = world:server()
	local workspace = s:service("Workspace")

	-- the start
	local Start = s.require("@game/ReplicatedStorage/Kit/Start")
	local folder, done = Things.new(s, "Folder"), {}
	local function module(name, how)
		local script = Things.new(s, "ModuleScript")
		script.Name, script.Parent = name, folder
		Things.state[script].module = how or function() return { start = function() table.insert(done, name) end } end
		return script
	end
	local data, shop, extra = module("Data"), module("Shop"), module("Extra")
	Start.run({ data, shop }, folder)
	check("the services start in the written order", table.concat(done, " ") == "Data Shop" and workspace:GetAttribute("ServerReady") == true)
	check("a file that is not in the list is told", string.find(s:loud("warn"), "Extra lies in", 1, true) ~= nil and not string.find(s:loud("warn"), "Shop lies in", 1, true))
	extra:Destroy()
	workspace:SetAttribute("ServerReady", nil)
	local broken, late = module("Broken", function() return { start = function() error("typing mistake") end } end), module("Late")
	local ok, problem = pcall(Start.run, { broken, late }, folder)
	check("a broken one stops the start loudly", not ok and string.find(problem, "Broken did not start", 1, true) ~= nil and string.find(problem, "typing mistake", 1, true) ~= nil and workspace:GetAttribute("ServerReady") == nil and workspace:GetAttribute("ServerProblem") == "Broken" and not table.find(done, "Late"))
	ok, problem = pcall(Start.run, { module("Empty", function() return {} end) })
	check("a module without start() is told", not ok and string.find(problem, "no function start()", 1, true) ~= nil)
	s.task.spawn(function() Start.run({ module("Slow", function() return { start = function() s.task.wait(20) end } end) }) end)
	world:run(9)
	check("a start that waits is told", string.find(s:loud("warn"), "Slow has been starting for 8 seconds", 1, true) ~= nil)

	-- the log
	local Log = s.require(KIT .. "Log")
	local before = #s.output
	for _ = 1, 500 do Log.warn("Test", "the same") end
	check("the same sentence is written once a minute", #s.output - before == 1)
	world:run(61) Log.warn("Test", "the same")
	check("then with its number", string.find(s.output[#s.output].text, "(501 times)", 1, true) ~= nil and Log.last(1)[1] == "501x [Test] the same")
	for index = 1, 300 do Log.warn("Test", "line " .. index) end
	check("it does not grow for ever", #Log.last(1000) == 200)
	check("an error is shown and stops nobody", (function() Log.fail("Test", "red") world:run(0.1) return string.find(s:loud("error"), "[Test] red", 1, true) ~= nil end)())

	-- platforms
	local Movers = s.require("@game/ReplicatedStorage/Kit/Movers")
	local jump, wrong, last = 0, 0, Movers.share(0, 3, 0.5)
	for step = 1, 2000 do
		local now = Movers.share(step * 0.01, 3, 0.5)
		jump = math.max(jump, math.abs(now - last))
		if now < 0 or now > 1 then wrong += 1 end
		last = now
	end
	check("a platform never jumps and stays between its ends", jump < 0.006 and wrong == 0 and Movers.share(3.2, 3, 0.5) == 1 and Movers.share(6.9, 3, 0.5) < 1e-9)
	local lift = Things.new(s, "Part")
	lift.CFrame = CFrame.new(5, 5, 5)
	lift:SetAttribute("To", Vector3.new(0, 20, 0)) lift:SetAttribute("Time", 2) lift:SetAttribute("Wait", 0)
	lift:AddTag("Mover") lift.Parent = workspace
	Movers.start()
	local low, high = 99, 0
	for _ = 1, 300 do world:run(1 / 60) low, high = math.min(low, lift.Position.Y), math.max(high, lift.Position.Y) end
	local expected = 5 + 20 * Movers.share(workspace:GetServerTimeNow(), 2, 0)
	check("a tag and two attributes make a lift, where the clock says", low < 5.3 and high > 24.7 and math.abs(lift.Position.Y - expected) < 0.6 and lift.Position.X == 5)
	local belt = Things.new(s, "Part")
	belt:SetAttribute("Speed", 12) belt:AddTag("Conveyor") belt.Parent = workspace
	world:run(0.1)
	check("a conveyor pushes along its front", (belt.AssemblyLinearVelocity - Vector3.new(0, 0, -12)).Magnitude < 1e-4)

	-- the spread of a shot
	local Aim = s.require("@game/ReplicatedStorage/Kit/Aim")
	local widest, same = 0, true
	for number = 1, 200 do
		local direction = Vector3.new(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5).Unit
		local one, two = Aim.spread(direction, 5, 6, number), Aim.spread(direction, 5, 6, number)
		for index, way in one do
			widest = math.max(widest, math.deg(math.acos(math.clamp(way:Dot(direction), -1, 1))))
			same = same and way == two[index] and math.abs(way.Magnitude - 1) < 1e-4
		end
	end
	check(string.format("pellets stay in the cone (%.2f of 5 degrees) and both sides get the same", widest), widest <= 5.01 and widest > 4 and same)
	check("straight up and down work too", #Aim.spread(Vector3.new(0, 1, 0), 5, 3, 1) == 3 and Aim.spread(Vector3.new(0, 1, 0), 0, 1, 1)[1] == Vector3.new(0, 1, 0))

	-- tables with holes
	local Values = s.require("@game/ReplicatedStorage/Kit/Values")
	ok, problem = pcall(Values.expect, { slime = { life = 5, size = Vector3.one }, bat = { size = Vector3.one } }, { life = 30, size = Vector3.one }, "Crowd")
	check("a hole in a table is named", not ok and string.find(problem, `Crowd: "bat" needs life, for example 30`, 1, true) ~= nil and pcall(Values.expect, { a = { life = 1 } }, { life = 30 }, "Crowd") and not pcall(Values.expect, {}, {}, "Crowd"))
	for _, name in { "Shop", "Quests", "Achievements", "Inventory", "Plots" } do
		ok, problem = pcall(s.require(KIT .. name).start, if name == "Plots" then { things = { wall = {} }, make = function() end } else { thing = {} }, {})
		if ok or not string.find(problem, `"{if name == "Plots" then "wall" else "thing"}" needs`, 1, true) then wrong += 1 end
	end
	check("the services say so at the start", wrong == 0)

	-- every module begins with its line
	if not planted then
		local ids, bad = {}, {}
		for _, place in { "ReplicatedStorage/Kit", "ServerScriptService/Kit" } do
			for _, name in fs.readDir(`{Lab.core}/{place}`) do
				local file = `{Lab.core}/{place}/{name}`
				if fs.isFile(file) then
					local lines = string.split(fs.readFile(file), "\n")
					local id, say = string.match(lines[2], "^%-%- @part ([%w%-]+) | (.+) | needs.*$")
					if lines[1] ~= "--!strict" or not id or ids[id] or #say > 170 then table.insert(bad, name) end
					ids[id or name] = true
				end
			end
		end
		local many = 0
		for _ in ids do many += 1 end
		check(`{many} modules, each with one id and one sentence {table.concat(bad, ", ")}`, many > 60 and #bad == 0)
	end
	s:die()
end, {
	{ "the next service starts although one broke", "Start", "error(`[Start] {module.Name} did not start, so the {side} stops here: {problem}`, 0)", "" },
	{ "the log writes every line", "Log", "if now - entry.told < PAUSE then", "if false then" },
	{ "the log grows for ever", "Log", "if #order > KEPT then", "if false then" },
	{ "a platform jumps back", "Movers", "return if turn < 1 then smooth else 1 - smooth", "return smooth" },
	{ "the cone is too wide", "Aim", "local out = math.tan(math.rad(degrees or 0))", "local out = 2 * math.tan(math.rad(degrees or 0))" },
	{ "both sides get another cone", "Aim", "Season.dice(number, index * 2)", "math.random()" },
	{ "a hole in a table is found by the first player", "Shop", "Values.expect(given, { price = { coins = 5 } }, \"Shop\")", "" },
})

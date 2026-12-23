--!nonstrict
-- Not a test: how long the core needs with many enemies and players. Prints a table; takes about ten seconds.
--	lune run tests/luau/measure
-- The times are from plain Luau on this machine, with the objects of the lab in the place of the engine. Compare them with
-- each other, not with a live server.
local Lab = require("./lab")
local roblox = require("@lune/roblox")
local Vector3 = roblox.Vector3
-- The rays of the lab are slow and say nothing about the engine, so here they always miss and only our own work is measured.
require("./lab/things").methods.Workspace.Raycast = function() return nil end
local KIT = "@game/ServerScriptService/Kit/"
local ENEMIES = { slime = { life = 30, harm = 0.001, size = Vector3.new(3, 3, 3), speed = 11, sight = 60, angle = 200, reach = 5, every = 1.4, leash = 120, stroll = 12 } }

local function crowd(enemies: number, players: number, map: number)
	local world = Lab.world({ frame = 1 / 10 })
	local s = world:server()
	local Crowd, Damage = s.require(KIT .. "Crowd"), s.require(KIT .. "Damage")
	Damage.start({ protect = 0 })
	Crowd.start(ENEMIES, { most = enemies, ground = function() return 0 end })
	local people = {}
	for id = 1, players do people[id] = s:join(id, "P" .. id, { place = Vector3.new(math.random() * map - map / 2, 3, math.random() * map - map / 2) }) end
	for _ = 1, enemies do Crowd.add("slime", Vector3.new(math.random() * map - map / 2, 0, math.random() * map - map / 2)) end
	world:run(5)
	local from, begun, long = #s.sent, os.clock(), 0
	for _ = 1, 100 do
		local step = os.clock()
		for _, player in people do player.Character:PivotTo(player.Character:GetPivot() + Vector3.new(math.random() * 3 - 1.5, 0, math.random() * 3 - 1.5)) end
		world:run(0.1)
		long = math.max(long, os.clock() - step)
	end
	local time = (os.clock() - begun) / 100 * 1000
	local bytes, messages, most = 0, 0, {}
	for index = from + 1, #s.sent do
		local sent = s.sent[index]
		if sent.name == "kitCrowd" then
			bytes += buffer.len(sent.args[1])
			messages += 1
			most[sent.player] = (most[sent.player] or 0) + buffer.len(sent.args[1])
		end
	end
	local worst = 0
	for _, sum in most do worst = math.max(worst, sum) end
	print(string.format("%5d enemies, %2d players, map %4d: %6.2f ms a step (10 a second), longest %6.2f; %5.1f kB/s per player, worst %5.1f; %5.1f messages/s each", enemies, players, map, time, long * 1000, bytes / 10 / players / 1000, worst / 10 / 1000, messages / 10 / players))
	s:die()
end
crowd(50, 8, 400)
crowd(300, 30, 600)
crowd(300, 30, 1500)
crowd(1000, 30, 1000)
crowd(1000, 30, 2500)

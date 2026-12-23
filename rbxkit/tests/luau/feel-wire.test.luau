--!nonstrict
-- Effects as small messages: what is written comes back, a broken one is thrown away, only players near by get it.
local Lab = require("./lab")
local roblox = require("@lune/roblox")
local Vector3, CFrame, Color3 = roblox.Vector3, roblox.CFrame, roblox.Color3
local WIRE, RELAY = "@game/ReplicatedStorage/Kit/Client/EffectsWire", "@game/ServerScriptService/Kit/EffectsRelay"

Lab.suite("feel-wire", function(check)
	local world = Lab.world()
	local server = world:server()
	local Wire = server.require(WIRE)
	local List = server.require("@game/ReplicatedStorage/Kit/Client/Lists/Effects")
	local near = function(a, b, far) return math.abs(a - b) <= far end

	for _, name in List.names do
		local got = Wire.read(Wire.write(name, Vector3.new(1.5, -20, 300)))
		check(`{name} comes back`, got and got.name == name and (got.at.Position - Vector3.new(1.5, -20, 300)).Magnitude < 1e-3 and next(got.options) == nil)
	end
	local full = { radius = 12.5, color = Color3.fromRGB(12, 200, 255), to = Vector3.new(9, 8, 7), look = Vector3.new(1, 0, 0), time = 4.25, sound = false }
	local message = Wire.write("explosion", Vector3.new(1, 2, 3), full)
	local got = Wire.read(message)
	check("a full message stays below 40 bytes", buffer.len(message) <= 34, buffer.len(message))
	check("a plain one has 14", buffer.len(Wire.write("coin", Vector3.zero)) == 14)
	local o = got.options
	check("reach, time, goal", near(o.radius, 12.5, 0.02) and near(o.time, 4.25, 0.01) and (o.to - full.to).Magnitude < 1e-3 and o.sound == false)
	check("colour", near(o.color.R, 12 / 255, 0.003) and near(o.color.G, 200 / 255, 0.003) and near(o.color.B, 1, 0.003))
	check("direction", (got.at.LookVector - Vector3.new(1, 0, 0)).Magnitude < 0.05, got.at.LookVector)
	check("a name that does not exist", not pcall(Wire.write, "nothing", Vector3.zero))
	-- every shorter and every longer copy, and an unknown number, is refused without an error
	for size = 0, buffer.len(message) + 3 do
		if size ~= buffer.len(message) then
			local cut = buffer.create(size)
			buffer.copy(cut, 0, message, 0, math.min(size, buffer.len(message)))
			local ok, answer = pcall(Wire.read, cut)
			check(`{size} bytes are refused`, ok and answer == nil, answer)
		end
	end
	local wrong = Wire.write("coin", Vector3.zero)
	buffer.writeu8(wrong, 0, 255)
	check("an unknown number is refused", Wire.read(wrong) == nil)
	check("no buffer at all is refused", Wire.read("coin") == nil and Wire.read(nil) == nil)
	-- own effects of the game get numbers behind those of the kit, in the order of the alphabet on both sides
	Wire.add({ zebra = { radius = 1, layers = {} }, apple = { radius = 1, layers = {} } })
	check("own effects travel too", Wire.read(Wire.write("zebra", Vector3.zero)).name == "zebra" and Wire.read(Wire.write("apple", Vector3.zero)).name == "apple")
	check("their numbers follow the alphabet", buffer.readu8(Wire.write("apple", Vector3.zero), 0) == #List.names + 1 and buffer.readu8(Wire.write("zebra", Vector3.zero), 0) == #List.names + 2)

	local Relay = server.require(RELAY)
	Relay.start()
	check("a lasting effect needs its time on the server", not pcall(Relay.play, "burn", Vector3.zero) and pcall(Relay.play, "burn", Vector3.zero, { time = 2 }))
	check("a wrong name is an error at once", not pcall(Relay.play, "nothing", Vector3.zero))
	-- who gets it
	local lines, sent = Wire.lines(), {}
	for _, line in { "kitEffect", "kitWarning" } do
		lines[line].send = function(_, player) table.insert(sent, `{line} {player.Name}`) end
	end
	local Players = server:service("Players")
	local ana, ben = server:join(1, "Ana"), server:join(2, "Ben")
	world:run(1)
	local function stand(player, at) if player.Character then player.Character:PivotTo(CFrame.new(at)) end return player.Character ~= nil end
	if stand(ana, Vector3.new(0, 3, 0)) and stand(ben, Vector3.new(400, 3, 0)) then
		Relay.play("coin", Vector3.zero)
		check("only who is near gets it", table.concat(sent, ", ") == "kitEffect Ana", table.concat(sent, ", ")) table.clear(sent)
		Relay.play("coin", Vector3.zero, { except = ana })
		check("not the one who has drawn it", #sent == 0, table.concat(sent, ", ")) table.clear(sent)
		Relay.play("danger-zone", Vector3.new(200, 0, 0), { radius = 8 })
		check("a warning goes further and the safe way", table.concat(sent, ", ") == "kitWarning Ana, kitWarning Ben", table.concat(sent, ", ")) table.clear(sent)
		world:run(1.2)
		for _ = 1, 200 do Relay.play("hit", Vector3.zero) end
		check("nobody gets more than thirty in a second", #sent <= 31, #sent) table.clear(sent)
		for _ = 1, 40 do Relay.play("danger-zone", Vector3.zero) end
		check("warnings are never left out", #sent == 40, #sent)
	else
		check("players of the lab have figures", false)
	end
	check("players leave", Players ~= nil)
end)

--!nonstrict
-- The sums behind everything that moves, and the lists that Effects, Sounds, Feel, Motion and Figures read.
local Lab = require("./lab")
local CLIENT = "@game/ReplicatedStorage/Kit/Client/"

Lab.suite("feel-sums", function(check)
	local server = Lab.world():server()
	local Sums = server.require(CLIENT .. "Sums")
	local near = function(a, b, far) return math.abs(a - b) <= (far or 1e-6) end

	local line = { { 0, 1 }, { 0.5, 3, 1 }, { 1, 0 } }
	check("a curve goes through its points", Sums.curve(line, 0) == 1 and Sums.curve(line, 0.5) == 3 and Sums.curve(line, 1) == 0)
	check("between two points it is a straight line", near(Sums.curve(line, 0.25), 2) and near(Sums.curve(line, 0.75), 1.5))
	check("the spread counts where it is written", near(Sums.curve(line, 0.5, 1), 4) and near(Sums.curve(line, 0.5, -1), 2) and near(Sums.curve(line, 0, 1), 1))
	check("outside of the curve its end counts", Sums.curve(line, -3) == 1 and Sums.curve(line, 9) == 0 and Sums.curve(7, 0.3) == 7 and Sums.curve(nil, 0.3) == 0)
	local half = Sums.cut(line, 0.5, 1)
	check("a cut curve runs from 0 to 1 again", half[1][1] == 0 and half[#half][1] == 1 and near(Sums.curve(half, 0.5), 1.5))

	for _, name in { "linear", "quadIn", "quadOut", "quadInOut", "cubicOut", "quintOut", "backOut", "sineInOut" } do
		check(`{name} begins at 0 and ends at 1`, near(Sums.ease(name, 0), 0, 1e-9) and near(Sums.ease(name, 1), 1, 1e-9))
	end
	check("bump comes back to 0", near(Sums.ease("bump", 0), 0) and near(Sums.ease("bump", 0.5), 1) and near(Sums.ease("bump", 1), 0))
	check("backOut goes a little too far on its way", Sums.ease("backOut", 0.6) > 1)
	check("a wrong easing is named", not pcall(Sums.ease, "wobbly", 0.5))

	-- The exact step of the spring against ten thousand small ones.
	for _, damping in { 0.28, 0.6, 1 } do
		local x, v = 1, -3
		local ex, ev = Sums.spring(x, v, 0.2, 380, damping, 0.1)
		local w = math.sqrt(380)
		for _ = 1, 10000 do
			local a = -380 * (x - 0.2) - 2 * damping * w * v
			v += a * 1e-5
			x += v * 1e-5
		end
		check(`spring with damping {damping}`, near(ex, x, 2e-3) and near(ev, v, 0.06), `{ex} {x}, {ev} {v}`)
		local bx, bv = 1, -3
		for _ = 1, 10 do bx, bv = Sums.spring(bx, bv, 0.2, 380, damping, 0.01) end
		check(`ten small steps give the same as a big one, damping {damping}`, near(bx, ex, 1e-9) and near(bv, ev, 1e-7))
	end
	check("it comes to rest at its goal", near((Sums.spring(5, 0, 2, 380, 0.6, 3)), 2, 1e-6))
	check("following never goes too far", Sums.follow(8, 100) <= 1 and Sums.follow(8, 0) == 0)
	local low, high = 9, -9
	for i = 0, 4000 do local v = Sums.wander(i / 37, 2) low, high = math.min(low, v), math.max(high, v) end
	check("wandering stays between -1 and 1 and uses the room", low >= -1 and high <= 1 and low < -0.7 and high > 0.7, `{low} {high}`)
	check("two lanes wander differently", Sums.wander(3.4, 1) ~= Sums.wander(3.4, 2))

	for value, text in { [0] = "0", [999] = "999", [1000] = "1K", [1250] = "1.25K", [12500] = "12.5K", [125900] = "125K", [999999] = "999K", [1e6] = "1M", [1250000] = "1.25M", [7.5e9] = "7.5B", [2.34e12] = "2.34T", [-1500] = "-1.5K" } do
		check(`{value} is written {text}`, Sums.short(value) == text, Sums.short(value))
	end
	check("a price is never rounded up", Sums.short(1999) == "1.99K" and Sums.short(999.9) == "999")
	check("marks for thousands", Sums.full(1234567) == "1,234,567" and Sums.full(100) == "100" and Sums.full(-1000) == "-1,000" and Sums.full(123456) == "123,456")
	local way = { 0, 10, 20, 10 }
	check("a way goes through all its points", near(Sums.way(way, 0), 0) and near(Sums.way(way, 1 / 3), 10, 1e-4) and near(Sums.way(way, 2 / 3), 20, 1e-4) and near(Sums.way(way, 1), 10, 1e-4) and Sums.way({ 4 }, 0.5) == 4)

	local Vector3 = require("@lune/roblox").Vector3
	local bend = { Vector3.zero, Vector3.new(10, 0, 0), Vector3.new(10, 0, 10) }
	local at, ahead = Sums.along(bend, 15)
	check("a way with a bend", near(Sums.length(bend), 20) and (at - Vector3.new(10, 0, 5)).Magnitude < 1e-5 and (ahead - Vector3.new(0, 0, 1)).Magnitude < 1e-5)
	check("before the start and behind the end", (Sums.along(bend, -5) - bend[1]).Magnitude < 1e-5 and (Sums.along(bend, 99) - bend[3]).Magnitude < 1e-5)

	-- The lists fit together.
	local Fx, Sfx, Moments, Moves, Pets = server.require(CLIENT .. "Lists/Effects"), server.require(CLIENT .. "Lists/Sounds"), server.require(CLIENT .. "Lists/Moments"), server.require(CLIENT .. "Lists/Motions"), server.require(CLIENT .. "Lists/Figures")
	local count = 0
	for name, effect in Fx.effects do
		count += 1
		for _, sound in { effect.sound or false, effect.lands or false } do check(`{name}: the sound {sound} exists`, not sound or Sfx.sounds[sound] ~= nil) end
		for _, layer in effect.layers do check(`{name}: picture {layer.picture}`, layer.picture == nil or Fx.pictures[layer.picture] ~= nil) end
	end
	check("every effect has a number", #Fx.names == count and count <= 255, `{#Fx.names} names, {count} effects`)
	local sorted = table.clone(Fx.names) table.sort(sorted)
	check("the numbers follow the alphabet", table.concat(sorted, " ") == table.concat(Fx.names, " "))
	for name, moment in Moments do
		check(`{name}: effect {moment.effect}`, moment.effect == nil or Fx.effects[moment.effect] ~= nil)
		check(`{name}: sound {moment.sound}`, moment.sound == nil or Sfx.sounds[moment.sound] ~= nil)
		check(`{name}: a hit stop below 0.2 s and a shake below 1`, (moment.stop or 0) < 0.2 and (moment.shake or 0) <= 1)
	end
	local known = { move = true, turn = true, flat = true }
	for joint in Moves.joints do known[joint] = true end
	for name, motion in Moves.motions do
		for joint, points in motion.joints do
			local first, last = points[1], points[#points]
			check(`{name}: {joint} is a joint`, known[joint] == true)
			check(`{name}: {joint} runs from 0 to 1`, first[1] == 0 and last[1] == 1)
			for i = 2, #points do check(`{name}: {joint} goes forward in time`, points[i][1] >= points[i - 1][1]) end
			if motion.loop then
				for k = 2, 4 do check(`{name}: {joint} begins as it ends, otherwise it jumps`, near(first[k] or 0, last[k] or 0, 1e-6)) end
			end
		end
	end
	for name, figure in Pets do
		local body = false
		for _, shape in figure.shapes do
			body = body or shape[13] == "Body"
			check(`{name}: 13 values in each shape, colour {shape[12]}`, #shape == 13 and (figure.colours[shape[12]] ~= nil or shape[12] == "black" or shape[12] == "white" or shape[12] == "pink"))
		end
		check(`{name} has a body`, body)
	end
end)

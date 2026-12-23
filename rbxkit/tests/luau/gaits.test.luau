--!nonstrict
-- How creatures move: every joint of every creature in the list against the numbers of Gaits, and the people that Kit/People dresses.
local Lab = require("./lab")
local CLIENT = "@game/ReplicatedStorage/Kit/Client/"

Lab.suite("gaits", function(check)
	local server = Lab.world():server()
	local Gaits, List, People = server.require(CLIENT .. "Gaits"), server.require(CLIENT .. "Lists/Creatures"), server.require(CLIENT .. "Lists/People")
	local function sum(call, ...)
		local all, given = {}, { ... }
		table.insert(given, function(joint, rx, ry, rz, mx, my, mz)
			local old = all[joint] or { 0, 0, 0, 0, 0, 0 }
			for i, value in { rx, ry, rz, mx or 0, my or 0, mz or 0 } do old[i] += value end
			all[joint] = old
		end)
		call(table.unpack(given))
		return all
	end
	for id, rig in List do
		local names, seen = {}, {}
		for _, piece in rig.pieces do
			check(`{id}.{piece.name} hangs on a piece that came before it`, piece.parent == nil or names[piece.parent] == true)
			names[piece.name] = true
			for _, shape in piece.plain or {} do seen[piece.name] = true check(`{id}.{piece.name} has a colour`, string.match(shape.colour or "", "^#%x%x%x%x%x%x$") ~= nil) end
		end
		check(`{id} can be seen without uploads`, next(seen) ~= nil)
		for _, eye in rig.eyes or {} do check(`{id}: the eye sits on a piece`, names[eye.on] == true) end
		for _, light in rig.lights or {} do check(`{id}: the light sits on a piece`, names[light.on] == true) end
		if not rig.motion then
			check(`{id} is a thing`, rig.thing == true)
			continue
		end
		local moved, sliding = 0, 0
		local at = function(moment) moment.height = rig.height return sum(Gaits.at, rig.motion, moment) end
		for joint in at({ time = 1.3, way = 1.1, walk = 1 }) do moved += if names[joint] then 1 else 0 end
		check(`{id} has joints that move`, moved >= 2)
		for i = 0, 200 do
			for joint, s in at({ time = i / 10, way = i / 3, walk = 1, talk = 1 }) do
				for k = 1, 6 do
					if s[k] ~= s[k] or math.abs(s[k]) > (if k <= 3 then 361 else 1.4) then check(`{id}.{joint} stays in bounds: {s[k]}`, false) end
				end
			end
			for joint, s in at({ time = i / 10, way = 7.7, walk = 0 }) do
				if string.find(joint, "Leg") and math.abs(s[1]) + math.abs(s[2]) + math.abs(s[3]) > 0.01 then sliding += 1 end
			end
		end
		check(`{id} stands still on its feet`, sliding == 0)
		local one, later = at({ time = 1, way = 3, walk = 1 }), at({ time = 4.4, way = 3, walk = 1 })
		for joint in one do
			if string.find(joint, "Leg") then check(`{id}.{joint} follows the way, not the clock`, math.abs(one[joint][1] - later[joint][1]) < 0.01) end
		end
		for _, when in { "near", "alone", "often" } do
			local habit = rig.habit[when]
			check(`{id}: its habit {habit} is a pose of its own`, habit == nil or rig.poses[habit] ~= nil)
		end
		for name, pose in rig.poses or {} do
			for piece, how in pose do
				if type(how) == "table" and (how.turn or how.move) then check(`{id}, pose {name}: {piece} is a piece`, names[piece] == true) end
			end
			for _, few in { pose.show or {}, pose.hide or {} } do for _, piece in few do check(`{id}, pose {name}: {piece} is a piece`, names[piece] == true) end end
		end
	end
	local best, moment = 0, 0
	for i = 0, 60 do
		local s = sum(Gaits.strike, i / 100)
		if s.Body and -s.Body[6] > best then best, moment = -s.Body[6], i / 100 end
	end
	check("a strike lands when it says", math.abs(moment - Gaits.strikeAt) < 0.03)
	check("a strike and a hit are over after 0.6 s", next(sum(Gaits.strike, 0.61)) == nil and next(sum(Gaits.hit, 0.61)) == nil)
	check("a hit starts at rest", math.abs(sum(Gaits.hit, 0).Body[1]) < 0.01)
	check("a fallen one lies on its side", math.abs(sum(Gaits.fall, 2, 1.5).Body[3] - 86) < 0.01)

	-- The people: everything they wear, hold and do is in the lists.
	local ids, looks, said, Moves = {}, {}, {}, server.require(CLIENT .. "Lists/Motions")
	for _, who in People.people do
		check(`{who.id} is there once and is no creature`, not ids[who.id] and List[who.id] == nil)
		ids[who.id] = true
		check(`{who.id}: body {who.body}`, who.body == "block" or People.bodies[who.body] ~= nil)
		check(`{who.id} has two lines that nobody else would say`, #who.says >= 2)
		for _, line in who.says do check(`{who.id}: "{line}" is short and his own`, #line <= 72 and not said[line]) said[line] = true end
		check(`{who.id} has a habit the kit can show`, Moves.motions[who.habit.often or who.habit.near or ""] ~= nil)
		check(`{who.id} holds something`, #(who.hold or {}) > 0)
		check(`{who.id} is dressed without an upload`, who.free.shirt > 0 and who.free.pants > 0)
		for _, move in { who.idle, table.unpack(who.gestures) } do check(`{who.id}: the motion {move} has a number`, People.animations[move] ~= nil) end
		for _, thing in who.hold or {} do check(`{who.id} holds a thing of the list`, List[thing.prop] ~= nil and List[thing.prop].thing == true) end
		for slot in who.slots do check(`{who.id}: slot {slot}`, slot == "Hair" or slot == "Hat" or slot == "Face" or slot == "Neck") end
		local look = `{who.free.shirt} {who.free.pants}`
		check(`{who.id} wears what nobody else wears`, not looks[look])
		looks[look] = true
	end
end)

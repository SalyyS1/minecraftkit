--!nonstrict
-- Values that fit a check and values that must be refused, made from the data of Net.describe().
-- So every message of every game can be forged without knowing the game:
--
--	for _, message in Net.describe() do
--		for _, values in Forge.wrong(message, sample) do server:hear(player, message.name, table.unpack(values, 1, values.n)) end
--	end
--
-- sample(class) gives an object of the world for messages that carry one.
local roblox = require("@lune/roblox")
local Vector3 = roblox.Vector3
local NAN, INF = 0 / 0, math.huge

local Forge = {}

function Forge.good(check, sample): any
	local kind = check.kind
	if kind == "whole" then
		return math.ceil(check.low)
	elseif kind == "number" then
		return (check.low + check.high) / 2
	elseif kind == "flag" then
		return true
	elseif kind == "text" then
		return string.rep("a", math.min(check.most, 5))
	elseif kind == "id" then
		return "a"
	elseif kind == "oneOf" then
		return check.of[1]
	elseif kind == "list" then
		return { Forge.good(check.of[1], sample) }
	elseif kind == "bytes" then
		return buffer.create(math.min(check.most, 8))
	elseif kind == "vector" then
		return Vector3.new(1, 2, 3)
	elseif kind == "direction" then
		return Vector3.new(0, 0, -1)
	elseif kind == "object" then
		return sample(check.class)
	end
	return Forge.good(check.of[1], sample) -- optional, either
end

-- Everything here must be refused by the check.
function Forge.bad(check, sample): { any }
	local kind = check.kind
	local list
	if kind == "whole" or kind == "number" then
		list = { "1", "", true, {}, NAN, INF, -INF, check.low - 1, check.high + 1, -1e300, 1e300, Vector3.new(1, 1, 1) }
		if kind == "whole" then
			table.insert(list, math.ceil(check.low) + 0.5)
			table.insert(list, math.ceil(check.low) + 1e-7)
		end
	elseif kind == "flag" then
		list = { 0, 1, "true", {} }
	elseif kind == "text" then
		list = { 5, true, {}, string.rep("a", check.most + 1), "\255\254", string.rep("x", 100_000) }
	elseif kind == "id" then
		list = { 5, true, {}, "", " ", "a b", "a\n", "../x", "a.b", "\0", "\255", string.rep("a", check.most + 1) }
	elseif kind == "oneOf" then
		list = { NAN, {}, "nothing of this kind", -12345.6 }
	elseif kind == "list" then
		local good = Forge.good(check.of[1], sample)
		local long, gap = {}, { [1] = good, [3] = good }
		for index = 1, check.most + 1 do
			long[index] = good
		end
		list = { "x", 5, true, long, gap, { name = good }, { [0] = good }, { good, extra = good } }
		for _, wrong in Forge.bad(check.of[1], sample) do
			table.insert(list, { good, wrong })
		end
	elseif kind == "bytes" then
		list = { "bytes", 5, {}, buffer.create(check.most + 1) }
	elseif kind == "vector" then
		list = { 5, "1,2,3", {}, { X = 1, Y = 2, Z = 3 }, Vector3.new(NAN, 0, 0), Vector3.new(0, INF, 0), Vector3.new(0, 0, check.high * 2) }
	elseif kind == "direction" then
		list = { 5, {}, Vector3.new(), Vector3.new(NAN, NAN, NAN), Vector3.new(0, 2, 0), Vector3.new(1e30, 0, 0), Vector3.new(0.5, 0, 0) }
	elseif kind == "object" then
		list = { 5, "Workspace", {}, sample("Sound"), sample("gone") }
	elseif kind == "optional" then
		return Forge.bad(check.of[1], sample) -- nothing is allowed here
	elseif kind == "either" then
		list = {}
		for _, one in check.of do
			for _, wrong in Forge.bad(one, sample) do
				if not check.test(wrong) then
					table.insert(list, wrong)
				end
			end
		end
	end
	return list
end

-- Lists of values for a whole message, each of them wrong in one place: a wrong value, one too few, one too many, nothing.
function Forge.wrong(message, sample): { { [any]: any } }
	local good = { n = #message.args }
	for index, check in message.args do
		good[index] = Forge.good(check, sample)
	end
	local list = {}
	local function add(change: (values: any) -> ())
		local values = table.clone(good)
		change(values)
		table.insert(list, values)
	end
	for index, check in message.args do
		for _, wrong in Forge.bad(check, sample) do
			add(function(values)
				values[index] = wrong
			end)
		end
		if check.kind ~= "optional" then
			add(function(values)
				values[index] = nil
			end)
		end
	end
	add(function(values)
		values.n += 1
		values[values.n] = "one too many"
	end)
	return list, good
end

return Forge

--!strict
-- Right and wrong values for the arguments of a message, made from Net.describe(). A check is { kind, low, high, most, class, of }.
--	Values.right(check)     one or more values that pass the shape: { 1, 2, 99 }
--	Values.wrong(check)     { { value, "a negative number" }, … } that must never pass
local Ids = require(script.Parent.Ids)

local Values = {}

function Values.right(check: any): { any }
	local kind = check.kind
	if kind == "whole" or kind == "number" then
		local low, high = check.low or 0, check.high or 100
		local list = { low }
		if low <= 1 and high >= 1 then
			table.insert(list, 1)
		end
		table.insert(list, high)
		return list
	elseif kind == "flag" then
		return { true, false }
	elseif kind == "text" then
		return { "Hello" }
	elseif kind == "id" then
		local list = {}
		for _, id in Ids.all() do
			if #id <= (check.most or 24) then
				table.insert(list, id)
			end
		end
		table.insert(list, "nothing_like_this")
		return list
	elseif kind == "oneOf" then
		return table.clone(check.of or { "x" })
	elseif kind == "list" then
		local member = Values.right(check.of[1])
		return { { member[1] }, {} }
	elseif kind == "bytes" then
		return { buffer.create(math.min(8, check.most or 8)) }
	elseif kind == "vector" then
		return { Vector3.new(0, 10, 0), Vector3.new(120, 10, 120) }
	elseif kind == "direction" then
		return { Vector3.new(0, 0, -1), Vector3.new(1, 0, 0) }
	elseif kind == "object" then
		return Ids.objects(check.class or "BasePart")
	elseif kind == "optional" then
		local list = Values.right(check.of[1])
		return list
	elseif kind == "either" then
		local list = {}
		for _, one in check.of do
			for _, value in Values.right(one) do
				table.insert(list, value)
			end
		end
		return list
	end
	-- nobody described this value: try what messages usually carry
	local list: { any } = {}
	for _, id in Ids.all() do
		table.insert(list, id)
	end
	table.insert(list, 1)
	return list
end

local NAN = 0 / 0
function Values.wrong(check: any): { { any } }
	local kind = check.kind
	local list: { { any } } = {
		{ nil, "nothing" }, { {}, "an empty table" }, { { id = "boots", price = 0, amount = 99 }, "a table with an own price" }, { true, "true" }, { workspace, "the Workspace" },
		{ NAN, "not a number" }, { math.huge, "an infinite number" }, { -math.huge, "a negative infinite number" }, { -1, "minus one" }, { -1000000, "a huge negative number" },
		{ 0.5, "a fraction" }, { 1e300, "a number with 300 digits" }, { "", "an empty text" }, { string.rep("a", 5000), "a text of 5,000 letters" }, { "\255\254", "broken letters" },
		{ "__index", "a name of Lua itself" }, { "nothing_like_this", "a thing that does not exist" }, { Vector3.new(NAN, NAN, NAN), "a place that is not a number" }, { Vector3.new(1e8, 0, 0), "a place 100 million studs away" },
	}
	if kind == "whole" or kind == "number" then
		table.insert(list, { tostring(check.high or 1), "a number written as text" })
		table.insert(list, { (check.high or 1) + 1, "one more than allowed" })
		table.insert(list, { (check.low or 0) - 1, "one less than allowed" })
	elseif kind == "id" or kind == "text" or kind == "oneOf" then
		table.insert(list, { 1, "a number instead of a name" })
		local id = Ids.all()[1]
		if id then
			table.insert(list, { string.upper(id), "a real name in capitals" })
			table.insert(list, { id .. " ", "a real name with a space" })
			table.insert(list, { { id }, "a list with a real name" })
		end
	elseif kind == "object" then
		table.insert(list, { game:GetService("Players").LocalPlayer, "his own player object" })
		table.insert(list, { Instance.new("Part"), "a part only he has" })
	end
	-- What fits the shape by chance is not wrong. Without a description everything stays in.
	if type(check.test) == "function" then
		local kept = {}
		for _, row in list do
			local ok, fits = pcall(check.test, row[1])
			if not (ok and fits) or row[2] == "a thing that does not exist" or row[2] == "a name of Lua itself" then
				table.insert(kept, row)
			end
		end
		return kept
	end
	return list
end

return Values

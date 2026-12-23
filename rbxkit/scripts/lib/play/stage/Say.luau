--!strict
-- One line of JSON per fact; the tool outside collects the lines that begin with "@rbx ". Places become short lists.
--	local say = Say.new(player)      say("step", { did = "You walked 8 steps", at = position })
local HttpService = game:GetService("HttpService")

local Say = {}

local function plain(value: any, depth: number): any
	local kind = typeof(value)
	if kind == "Vector3" then
		return { math.floor(value.X * 10 + 0.5) / 10, math.floor(value.Y * 10 + 0.5) / 10, math.floor(value.Z * 10 + 0.5) / 10 }
	elseif kind == "CFrame" then
		local list = { value:GetComponents() }
		for i, number in list do
			list[i] = math.floor(number * 10000 + 0.5) / 10000
		end
		return list
	elseif kind == "number" then
		if value ~= value or math.abs(value) == math.huge then
			return tostring(value)
		end
		return math.floor(value * 1000 + 0.5) / 1000
	elseif kind == "table" then
		if depth > 7 then
			return "..."
		end
		local copy = {}
		for key, member in value do
			copy[if type(key) == "number" then key else tostring(key)] = plain(member, depth + 1)
		end
		return copy
	elseif kind == "string" then
		return if utf8.len(value) then value else string.gsub(value, "[\128-\255]", "?")
	elseif kind == "boolean" or kind == "nil" then
		return value
	end
	return tostring(value)
end
Say.plain = plain

function Say.new(player: Player?): (string, any?) -> ()
	return function(kind: string, row: any?)
		local out = plain(row or {}, 0)
		out.kind = kind
		out.who = player and player.Name
		print("@rbx " .. HttpService:JSONEncode(out))
	end
end

return Say

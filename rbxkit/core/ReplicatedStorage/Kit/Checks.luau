--!strict
-- @part checks | the kinds of values a message may carry; Net uses them, a test can read them | needs
-- Nobody needs this file directly: Net.whole, Net.text and the others come from here.
--
--	local amount = Checks.whole(1, 99)
--	amount.test(3)      -- true
--	amount.test(1.5)    -- false, also for text, infinite, "not a number" and nil
--	amount.say          -- "a whole number from 1 to 99"
--
-- A check looks at the shape of one value only. No Roblox service is used, so tests can run it anywhere.
export type Check = {
	kind: string, -- "whole", "text" and so on: the name of the function that made it
	say: string, -- for people
	test: (value: any) -> boolean,
	low: number?,
	high: number?,
	most: number?, -- longest text, longest list
	class: string?,
	of: { any }?, -- the allowed values, or the check of the members
}

local Checks = {}

-- A number that can be used: not infinite. "Not a number" fails every comparison, so it is refused here too.
local function real(value: any): boolean
	return type(value) == "number" and value < math.huge and value > -math.huge
end
Checks.real = real

function Checks.whole(low: number, high: number): Check
	return {
		kind = "whole",
		say = `a whole number from {low} to {high}`,
		low = low,
		high = high,
		test = function(value)
			return real(value) and value % 1 == 0 and value >= low and value <= high
		end,
	}
end

function Checks.number(low: number, high: number): Check
	return {
		kind = "number",
		say = `a number from {low} to {high}`,
		low = low,
		high = high,
		test = function(value)
			return real(value) and value >= low and value <= high
		end,
	}
end

function Checks.flag(): Check
	return {
		kind = "flag",
		say = "true or false",
		test = function(value)
			return type(value) == "boolean"
		end,
	}
end

-- Free text. Before other players may read it, it must go through TextFilter.
function Checks.text(most: number): Check
	return {
		kind = "text",
		say = `a text of up to {most} bytes`,
		most = most,
		test = function(value)
			return type(value) == "string" and #value <= most and utf8.len(value) ~= nil
		end,
	}
end

-- The name of a thing: letters, digits, _ and -, at least one of them.
function Checks.id(most: number): Check
	return {
		kind = "id",
		say = `an id of 1 to {most} letters, digits, _ or -`,
		most = most,
		test = function(value)
			return type(value) == "string" and #value <= most and string.find(value, "^[%w_%-]+$") ~= nil
		end,
	}
end

function Checks.oneOf(...: any): Check
	local allowed = { ... }
	local words = {}
	for _, value in allowed do
		table.insert(words, tostring(value))
	end
	return {
		kind = "oneOf",
		say = `one of: {table.concat(words, ", ")}`,
		of = allowed,
		test = function(value)
			return value ~= nil and table.find(allowed, value) ~= nil
		end,
	}
end

-- A list without gaps. `most` is needed: a list without an end is a way to stop a server.
function Checks.list(check: Check, most: number): Check
	return {
		kind = "list",
		say = `a list of up to {most} times {check.say}`,
		most = most,
		of = { check },
		test = function(value)
			if type(value) ~= "table" then
				return false
			end
			local count = 0
			for key, member in value do
				count += 1
				if key ~= count or count > most or not check.test(member) then
					return false
				end
			end
			return true
		end,
	}
end

-- Raw bytes, for many small numbers in one message.
function Checks.bytes(most: number): Check
	return {
		kind = "bytes",
		say = `up to {most} raw bytes`,
		most = most,
		test = function(value)
			return type(value) == "buffer" and buffer.len(value) <= most
		end,
	}
end

-- A place in the world, no farther from the centre than `reach`. Whether the player may be there is another question.
function Checks.vector(reach: number?): Check
	local far = reach or 100_000
	return {
		kind = "vector",
		say = `a place within {far} studs of the centre`,
		high = far,
		test = function(value)
			if typeof(value) ~= "Vector3" then
				return false
			end
			for _, part in { value.X, value.Y, value.Z } do
				if not real(part) or math.abs(part) > far then
					return false
				end
			end
			return true
		end,
	}
end

-- A direction has the length 1. Zero or broken directions make every later comparison lie ("hit at distance 0").
function Checks.direction(): Check
	return {
		kind = "direction",
		say = "a direction of length 1",
		test = function(value)
			if typeof(value) ~= "Vector3" then
				return false
			end
			local length = math.sqrt(value.X * value.X + value.Y * value.Y + value.Z * value.Z)
			return real(length) and math.abs(length - 1) < 0.01
		end,
	}
end

-- An object of the world that is still there. Ask yourself in the handler whether this player may touch it.
function Checks.object(class: string): Check
	return {
		kind = "object",
		say = `an object of the class {class} in the world`,
		class = class,
		test = function(value)
			if typeof(value) ~= "Instance" then
				return false
			end
			local object = value :: any
			return object:IsA(class) and object:IsDescendantOf(game)
		end,
	}
end

function Checks.optional(check: Check): Check
	return {
		kind = "optional",
		say = `{check.say}, or nothing`,
		of = { check },
		test = function(value)
			return value == nil or check.test(value)
		end,
	}
end

-- Anything at all. Only for messages from the server; Net refuses it for messages of players.
function Checks.any(): Check
	return {
		kind = "any",
		say = "anything",
		test = function()
			return true
		end,
	}
end

-- One of several kinds, for example the value of a setting: Net.either(Net.flag(), Net.number(0, 1)).
function Checks.either(...: Check): Check
	local kinds = { ... }
	local words = {}
	for _, check in kinds do
		table.insert(words, check.say)
	end
	return {
		kind = "either",
		say = table.concat(words, " or "),
		of = kinds,
		test = function(value)
			for _, check in kinds do
				if check.test(value) then
					return true
				end
			end
			return false
		end,
	}
end

-- About how many bytes a value takes on its way, a little too many rather than too few.
function Checks.size(value: any): number
	local kind = type(value)
	if kind == "string" then
		return #value + 3
	elseif kind == "buffer" then
		return buffer.len(value) + 4
	elseif kind == "table" then
		local sum = 3
		for key, member in value do
			sum += Checks.size(member) + (if type(key) == "string" then #key + 1 else 1)
		end
		return sum
	end
	return if kind == "boolean" then 2 elseif kind == "number" then 9 else 21
end

return Checks

-- Whether a literal can be stored in a property or passed to a parameter of a given type token (see
-- `typeToken` in src/api/build.luau). Every verdict was verified in the engine:
--
--   * Instance, Vector3-like datatypes: only a value of that type is accepted; anything else throws.
--   * string: a number is converted; a boolean or table throws when assigned and is passed with a warning.
--   * number: a numeric string converts. A boolean or non-numeric string is stored as 0 with a warning when
--     assigned; passed to a parameter, a non-numeric string or table throws and a boolean converts.
--   * bool: any assigned value converts; a string or table passed to a parameter throws.
--   * enum: a name, number or EnumItem is accepted; a boolean, table or nil is not. An unknown name throws
--     when assigned, but is silently accepted as an argument.
--   * nil: only a type with no nil value rejects it.

local api = require("@api")
local literal = require("@util/literal")

export type Where = "assign" | "argument"
export type Verdict = { severity: "error" | "warning", reason: string }

local function describe(lit: literal.Literal): string
	if lit.kind == "nil" then
		return "nil"
	end
	return if lit.kind == "table" then "a table" else `a {lit.kind}`
end

local function check(token: string, lit: literal.Literal, where: Where): Verdict?
	local optional = token:sub(-1) == "?"
	local base = if optional then token:sub(1, -2) else token
	local kind = lit.kind
	local given = describe(lit)

	if kind == "nil" then
		if where == "argument" or optional then
			return nil
		end
		if base ~= "number" and base ~= "bool" and base ~= "Instance" then
			return { severity = "error", reason = `{base} expected, got nil` }
		end
		return nil
	end

	local isAssign = where == "assign"
	if base == "string" then
		if kind == "boolean" or kind == "table" then
			return {
				severity = if isAssign then "error" else "warning",
				reason = `{base} expected, got {given}`,
			}
		end
	elseif base == "number" then
		local numeric = kind == "string" and tonumber(lit.text :: string) ~= nil
		if isAssign and (kind == "boolean" or kind == "table" or (kind == "string" and not numeric)) then
			return { severity = "warning", reason = `number expected, got {given}; the engine stores 0` }
		elseif not isAssign and (kind == "table" or (kind == "string" and not numeric)) then
			return { severity = "error", reason = `number expected, got {given}` }
		end
	elseif base == "bool" then
		if not isAssign and (kind == "string" or kind == "table") then
			return { severity = "error", reason = `bool expected, got {given}` }
		end
	elseif base == "Instance" then
		if kind ~= "nil" then
			return { severity = "error", reason = `Instance expected, got {given}` }
		end
	elseif base:sub(1, 5) == "Enum." then
		local enumName = base:sub(6)
		if kind == "boolean" or kind == "table" then
			return { severity = "error", reason = `{enumName} expected, got {given}` }
		end
		if isAssign and kind == "string" and tonumber(lit.text :: string) == nil then
			local items = api.enum(enumName)
			if items and items[lit.text :: string] == nil then
				return { severity = "error", reason = `'{lit.text}' is not an item of Enum.{enumName}` }
			end
		end
	else
		return { severity = "error", reason = `{base} expected, got {given}` }
	end
	return nil
end

return table.freeze({ check = check })

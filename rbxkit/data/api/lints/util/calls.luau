-- Reading the arguments of a call: the list, and whether the list can be trusted to be the whole story.

local syntax = require("@std/syntax")

-- The arguments of `call` in order. `call.arguments` is iterable but has no length or index.
local function args(call: syntax.CstExprCall): { syntax.CstExpr }
	local found: { syntax.CstExpr } = {}
	for _, arg in call.arguments do
		table.insert(found, arg)
	end
	return found
end

-- True when the last argument can stand for several values (`...`, `unpack(t)`, `table.unpack(t)`), so the number of
-- arguments the call really passes is not known. A rule that judges an argument count must not report such a call.
-- Parentheses cut a list to one value, so `(...)` and `(unpack(t))` are not expanded. Any other trailing call could
-- return several values in Luau, but it is not treated as one: most are ordinary functions that return one, and
-- reporting a call with a trailing `name()` is what the rules using this want. `unpack` and `table.unpack` are the
-- calls that spread a list on purpose.
local function mayExpand(arguments: { syntax.CstExpr }): boolean
	local last = arguments[#arguments]
	if not last then
		return false
	end
	if last.tag == "vararg" then
		return true
	elseif last.tag == "call" then
		local func = (last :: syntax.CstExprCall).func
		if func.tag == "global" then
			return (func :: syntax.CstExprGlobal).name.text == "unpack"
		elseif func.tag == "indexname" then
			local indexed = func :: syntax.CstExprIndexName
			return indexed.index.text == "unpack"
				and indexed.expression.tag == "global"
				and (indexed.expression :: syntax.CstExprGlobal).name.text == "table"
		end
	end
	return false
end

return table.freeze({ args = args, mayExpand = mayExpand })

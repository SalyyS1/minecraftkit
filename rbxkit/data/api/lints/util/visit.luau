-- Visitor setup that several rules repeat.

local syntax = require("@std/syntax")

-- Makes `v` stop at every function: a function expression, `function name()` and `local function name()`. A nested
-- function runs later, in a context the rule cannot know, so a rule that is judging what a body does at a given point
-- does not look inside it. Returns `v`, so `local v = visit.skipFunctions(visitor.create())` works.
local function skipFunctions(v: any): any
	v.visitExprFunction = function(_: syntax.CstExprFunction)
		return false
	end
	v.visitStatFunction = function(_: syntax.CstStatFunction)
		return false
	end
	v.visitStatLocalFunction = function(_: syntax.CstStatLocalFunction)
		return false
	end
	return v
end

return table.freeze({ skipFunctions = skipFunctions })

-- Member accesses that are the guarded part of a `pcall` or `xpcall`.

local calls = require("@util/calls")
local literal = require("@util/literal")
local syntax = require("@std/syntax")
local visit = require("@util/visit")
local visitor = require("@std/syntax/visitor")

export type Guarded = {
	-- Members accessed in the body of a function passed as the first argument.
	body: { [syntax.CstExpr]: true },
	-- Members passed as the first argument itself (`pcall(game.GetEngineFeature, game)`). Only a Function member defers
	-- its security check to the call `pcall` protects: a property or event is read before `pcall` starts.
	direct: { [syntax.CstExpr]: true },
}

-- The member accesses (`a.b`, `a:b`) in `root` that `pcall` or `xpcall` guards. A nested function in a guarded body runs
-- later and is not guarded by this call, and neither is an `xpcall` handler or any other argument: they are evaluated
-- before the call starts. Parentheses and casts are looked through. Only the globals `pcall` and `xpcall` count.
local function members(root: syntax.CstStatBlock): Guarded
	local body: { [syntax.CstExpr]: true } = {}
	local direct: { [syntax.CstExpr]: true } = {}

	local scan = visitor.create()
	scan.visitExprCall = function(call: syntax.CstExprCall)
		local func = literal.unwrap(call.func)
		if func.tag ~= "global" then
			return true
		end
		local callee = (func :: syntax.CstExprGlobal).name.text
		if callee ~= "pcall" and callee ~= "xpcall" then
			return true
		end
		local argument = calls.args(call)[1]
		if not argument then
			return true
		end
		local first = literal.unwrap(argument)
		if first.tag == "indexname" then
			direct[first] = true
		elseif first.tag == "function" then
			local inside = visit.skipFunctions(visitor.create())
			inside.visitExprIndexName = function(node: syntax.CstExprIndexName)
				body[node] = true
				return true
			end
			visitor.visit((first :: syntax.CstExprFunction).body, inside)
		end
		return true
	end
	visitor.visit(root, scan)

	return { body = body, direct = direct }
end

return table.freeze({ members = members })

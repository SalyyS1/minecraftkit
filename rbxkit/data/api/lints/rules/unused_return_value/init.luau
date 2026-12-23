-- Checks for a statement that calls a function which only builds and returns a value, and throws the value away.

local api = require("@api")
local datatypeCall = require("@util/datatype_call")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "unused_return_value"

local function returnsValue(datatype: string, method: string): boolean
	local found = api.datatype(datatype)
	return found ~= nil and found.returns ~= nil and found.returns[method] == true
end

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}

	local v = visitor.create()
	v.visitStatExpr = function(statement: syntax.CstStatExpr)
		local call = statement.expression
		if call.tag ~= "call" then
			return true
		end
		local datatype, method, args = datatypeCall.staticName(call :: syntax.CstExprCall)
		if not datatype or not method or not args or not returnsValue(datatype, method) then
			return true
		end
		-- The update is the effect. The returned number is the old value, and dropping it is normal.
		if datatype == "SharedTable" and method == "increment" then
			return true
		end
		if datatype == "Instance" and method == "new" then
			-- The second argument is the parent, and a trailing call or `...` may supply it.
			local last = args[#args]
			if #args ~= 1 or (last :: syntax.CstExpr).tag == "call" or (last :: syntax.CstExpr).tag == "vararg" then
				return true
			end
		end
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				call.location,
				`The value {datatype}.{method} returns is never used. Assign it to a variable, return it, or remove the call.`,
				"warning",
				api.datatypeUrl(datatype)
			)
		)
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

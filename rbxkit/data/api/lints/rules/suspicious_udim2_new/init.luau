-- Checks for `UDim2.new` called with one, two or three arguments.

local api = require("@api")
local datatypeCall = require("@util/datatype_call")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "suspicious_udim2_new"

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}

	local v = visitor.create()
	v.visitExprCall = function(call: syntax.CstExprCall)
		local args = datatypeCall.staticCall(call, "UDim2", "new")
		if not args or datatypeCall.mayExpand(args) then
			return true
		end
		-- The rule judges only the count, and any trailing call (`UDim2.new(getSize())`) may return the missing values.
		local last = args[#args]
		if last and last.tag == "call" then
			return true
		end

		local count = #args
		if count < 1 or count > 3 then
			return true
		end
		if count == 2 then
			local hasNumber = datatypeCall.numberValue(args[1]) ~= nil or datatypeCall.numberValue(args[2]) ~= nil
			if not hasNumber then
				return true
			end
		end

		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				call.location,
				`UDim2.new takes four numbers (xScale, xOffset, yScale, yOffset) or two UDim values, not {count}. UDim2.fromScale and UDim2.fromOffset take two numbers.`,
				"warning",
				api.datatypeUrl("UDim2")
			)
		)
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

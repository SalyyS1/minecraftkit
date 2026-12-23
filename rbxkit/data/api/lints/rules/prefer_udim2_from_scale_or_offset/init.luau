-- Checks for `UDim2.new` where the scale pair or the offset pair is the literal `0`.

local api = require("@api")
local datatypeCall = require("@util/datatype_call")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "prefer_udim2_from_scale_or_offset"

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
		if not args or #args ~= 4 or datatypeCall.mayExpand(args) then
			return true
		end

		local function isZero(expr: syntax.CstExpr): boolean
			return datatypeCall.numberValue(expr) == 0
		end
		local scaleOnly = isZero(args[2]) and isZero(args[4])
		local offsetOnly = isZero(args[1]) and isZero(args[3])
		-- All four zero fits both forms equally, so neither is suggested.
		if scaleOnly == offsetOnly then
			return true
		end

		local method = if scaleOnly then "fromScale" else "fromOffset"
		local first, second = args[if scaleOnly then 1 else 2], args[if scaleOnly then 3 else 4]
		local firstText, secondText = datatypeCall.sourceText(first), datatypeCall.sourceText(second)
		local fix = if firstText
				and secondText
				and not datatypeCall.hasComment(call)
			then { location = call.location, fix = `UDim2.{method}({firstText}, {secondText})` }
			else nil

		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				call.location,
				`UDim2.new with a zero {if scaleOnly then "offset" else "scale"} pair reads more clearly as UDim2.{method}.`,
				"info",
				api.datatypeUrl("UDim2"),
				fix
			)
		)
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

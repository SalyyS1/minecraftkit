-- Checks for `Color3.new` called with a number literal outside the range 0 to 1.

local api = require("@api")
local datatypeCall = require("@util/datatype_call")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "color3_new_out_of_range"
-- Small values above 1 (`Color3.new(2, 2, 2)`) are often deliberate overbright colors for Neon or glow, and fromRGB
-- would turn them almost black, so the fix needs a component this large to be sure 0 to 255 was meant.
local FROM_RGB_ABOVE = 25

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}

	local v = visitor.create()
	v.visitExprCall = function(call: syntax.CstExprCall)
		local args = datatypeCall.staticCall(call, "Color3", "new")
		if not args or datatypeCall.mayExpand(args) then
			return true
		end

		-- The first literal outside 0 to 1, for the message; nil when every literal is in range.
		local offending: number? = nil
		local values: { number? } = {}
		for i = 1, math.min(#args, 3) do
			local value = datatypeCall.numberValue(args[i])
			values[i] = value
			if value and (value > 1 or value < 0) and not offending then
				offending = value
			end
		end
		if not offending then
			return true
		end

		-- fromRGB takes whole numbers from 0 to 255; offer it only when the call is clearly that.
		local fixable = #args == 3
		local largest = 0
		if fixable then
			for i = 1, 3 do
				local value = values[i]
				if not value or value ~= math.floor(value) or value < 0 or value > 255 then
					fixable = false
					break
				end
				largest = math.max(largest, value)
			end
		end
		if largest <= FROM_RGB_ABOVE then
			fixable = false
		end

		local func = call.func :: syntax.CstExprIndexName
		local suggestion = if fixable
			then " It looks like 0 to 255 values, so use Color3.fromRGB."
			else " For 0 to 255 values use Color3.fromRGB."
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				call.location,
				`Color3.new takes components from 0 to 1, but {offending} is outside that range.{suggestion}`,
				"warning",
				api.datatypeUrl("Color3"),
				if fixable then { location = func.indexLocation, fix = "fromRGB" } else nil
			)
		)
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

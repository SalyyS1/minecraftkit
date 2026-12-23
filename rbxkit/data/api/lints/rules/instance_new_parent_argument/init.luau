-- Checks for `Instance.new` called with a parent as its second argument.

local api = require("@api")
local calls = require("@util/calls")
local datatypeCall = require("@util/datatype_call")
local literal = require("@util/literal")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "instance_new_parent_argument"

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local instance = api.datatype("Instance")
	if not instance or not instance.static.new then
		return {}
	end
	local violations = {}

	local v = visitor.create()
	v.visitTypeTypeof = function()
		return false
	end
	v.visitExprCall = function(call: syntax.CstExprCall)
		local args = datatypeCall.staticCall(call, "Instance", "new")
		if not args or #args < 2 or (#args == 2 and calls.mayExpand(args)) then
			return true
		end
		local parent = literal.of(args[2])
		if parent and parent.kind == "nil" then
			return true
		end
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				call.location,
				"Instance.new's parent argument puts the instance in the game before its properties are set. Create it, set the properties, and assign Parent last.",
				"info",
				api.datatypeUrl("Instance")
			)
		)
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

-- Checks for use of a member that the API dump tags `NotScriptable`.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "not_scriptable_member"

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)

	local v = visitor.create()
	v.visitExprIndexName = function(node: syntax.CstExprIndexName)
		local receiver = resolver.classOf(node.expression)
		if not receiver then
			return true
		end
		local member, owner, canonical = api.findMember(receiver.className, node.index.text)
		if member and owner and member.notScriptable then
			local shown = canonical or node.index.text
			table.insert(
				violations,
				violation(
					name,
					sourcepath,
					node.indexLocation,
					`{owner}.{shown} is not scriptable.`,
					"error",
					api.classUrl(owner, shown)
				)
			)
		end
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

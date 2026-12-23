-- Checks for assignments to an engine property that the API dump marks `ReadOnly`.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

local name = "assign_to_readonly"

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)
	local assignTargets = writes.targets(root)

	local v = visitor.create()
	v.visitExprIndexName = function(node: syntax.CstExprIndexName)
		if not assignTargets[node] or node.accessor.text ~= "." then
			return true
		end
		local receiver = resolver.classOf(node.expression)
		if not receiver then
			return true
		end
		local member, owner, canonical = api.findMember(receiver.className, node.index.text)
		-- not_scriptable_member already reports a member scripts cannot use at all.
		if
			member
			and owner
			and member.kind == api.MemberKind.Property
			and member.readOnly
			and not member.notScriptable
		then
			local shown = canonical or node.index.text
			table.insert(
				violations,
				violation(
					name,
					sourcepath,
					node.indexLocation,
					`{owner}.{shown} is read-only and can't be assigned.`,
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

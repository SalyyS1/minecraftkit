-- Checks for assignments to a property of a Luau library, such as `math.pi`.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local path = require("@std/path")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

local name = "assign_to_library_property"

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local assignTargets = writes.targets(root, true)

	local v = visitor.create()
	v.visitExprIndexName = function(node: syntax.CstExprIndexName)
		if not assignTargets[node] then
			return true
		end
		local owner = literal.globalName(node.expression)
		if not owner or not api.isLibraryProperty(owner, node.index.text) then
			return true
		end
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				node.indexLocation,
				`{owner}.{node.index.text} is read-only and can't be assigned.`,
				"error",
				api.libraryUrl(owner)
			)
		)
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

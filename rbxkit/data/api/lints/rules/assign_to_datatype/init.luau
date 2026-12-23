-- Checks for assignments to a constant or function of an engine datatype, such as `Vector3.zero`.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local path = require("@std/path")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

local name = "assign_to_datatype"

local function report(
	violations: { lintTypes.LintViolation },
	sourcepath: path.Path?,
	owner: string,
	shown: string,
	location: syntax.Span
)
	table.insert(
		violations,
		violation(
			name,
			sourcepath,
			location,
			`{owner}.{shown} is read-only and can't be assigned.`,
			"error",
			api.datatypeUrl(owner)
		)
	)
end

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
		local datatype = owner and api.datatype(owner)
		if owner and datatype and datatype.static[node.index.text] then
			report(violations, sourcepath, owner, node.index.text, node.indexLocation)
		end
		return true
	end
	v.visitExprIndexExpr = function(node: syntax.CstExprIndexExpr)
		if not assignTargets[node] then
			return true
		end
		local key = literal.of(node.index)
		local owner = literal.globalName(node.expression)
		local datatype = owner and api.datatype(owner)
		if key and key.kind == "string" and key.text and owner and datatype and datatype.static[key.text] then
			report(violations, sourcepath, owner, key.text, node.index.location)
		end
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

-- Checks for a member written with a lowercase first letter.

local api = require("@api")
local calls = require("@util/calls")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

local name = "prefer_canonical_case"

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)
	local assignTargets = writes.targets(root)
	-- Every `.name` in the path a `require(...)` is given.
	local requirePaths: { [syntax.CstExprIndexName]: true } = {}

	local function report(node: syntax.CstExprIndexName, canonical: string, target: string)
		local assigned = assignTargets[node]
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				node.indexLocation,
				if assigned
					then `'{node.index.text}' can't be assigned: the engine accepts a lowercase name only when reading or calling. Use '{canonical}'.`
					else `'{node.index.text}' works but is a nonstandard lowercase name. Use '{canonical}'.`,
				if assigned then "error" else "info",
				target,
				{ location = node.index.location, fix = canonical }
			)
		)
	end
	local v = visitor.create()
	v.visitExprCall = function(call: syntax.CstExprCall)
		if call.func.tag == "global" and (call.func :: syntax.CstExprGlobal).name.text == "require" then
			local first = calls.args(call)[1]
			-- Look through `(...)` and `:: ModuleScript`, and through a `["child-module"]` step, which has no name
			-- of its own to mark.
			local node = if first then literal.unwrap(first) else nil
			while node and (node.tag == "indexname" or node.tag == "index") do
				if node.tag == "indexname" then
					requirePaths[node :: syntax.CstExprIndexName] = true
				end
				node = literal.unwrap((node :: any).expression)
			end
		end
		return true
	end
	v.visitExprIndexName = function(node: syntax.CstExprIndexName)
		if requirePaths[node] then
			return true
		end
		local key = node.index.text
		local receiver = resolver.classOf(node.expression)
		if not receiver then
			return true
		end
		local member, owner, canonical = api.findMember(receiver.className, key)
		if not member or not owner or not canonical then
			return true
		end
		-- assign_to_readonly owns this token; capitalizing it would only lead to that error.
		if assignTargets[node] and member.readOnly then
			return true
		end
		-- deprecated_api owns every deprecated member; a second fix on the token would conflict, and the
		-- capitalized name may itself be deprecated.
		if member.deprecated then
			return true
		end
		report(node, canonical, api.classUrl(owner, canonical))
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

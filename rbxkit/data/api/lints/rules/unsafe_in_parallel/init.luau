-- Checks for a member used in a parallel phase that its thread safety does not allow.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local parallel = require("@util/parallel")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visit = require("@util/visit")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

local name = "unsafe_in_parallel"

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)
	local assignTargets = writes.targets(root)
	local reported: { [syntax.CstExpr]: true } = {}

	local function report(location: syntax.Span, node: syntax.CstExpr, message: string, owner: string, member: string)
		if reported[node] then
			return
		end
		reported[node] = true
		table.insert(violations, violation(name, sourcepath, location, message, "error", api.classUrl(owner, member)))
	end

	-- Checks what a statement does in a parallel phase. Nested functions are skipped: they run later.
	local function scan(statement: syntax.CstStat)
		local v = visit.skipFunctions(visitor.create())

		v.visitExprCall = function(call: syntax.CstExprCall)
			if call.func.tag ~= "indexname" then
				return true
			end
			local func = call.func :: syntax.CstExprIndexName
			if func.accessor.text ~= ":" then
				return true
			end
			local receiver = resolver.classOf(func.expression)
			if not receiver then
				return true
			end
			local member, owner, canonical = api.findMember(receiver.className, func.index.text)
			if member and owner and member.kind == api.MemberKind.Function and member.threadSafety == "Unsafe" then
				local shown = canonical or func.index.text
				report(
					func.indexLocation,
					func,
					`{owner}:{shown} is not safe to call in parallel code; it throws unless the script has synchronized.`,
					owner,
					shown
				)
			end
			return true
		end

		v.visitExprIndexName = function(node: syntax.CstExprIndexName)
			if node.accessor.text ~= "." then
				return true
			end
			local receiver = resolver.classOf(node.expression)
			if not receiver then
				return true
			end
			local member, owner, canonical = api.findMember(receiver.className, node.index.text)
			if not member or not owner or member.kind ~= api.MemberKind.Property or not member.threadSafety then
				return true
			end
			local shown = canonical or node.index.text
			if assignTargets[node] and member.threadSafety ~= "Safe" then
				report(
					node.indexLocation,
					node,
					`{owner}.{shown} cannot be written in parallel code; it is {if member.threadSafety
							== "ReadSafe"
						then "read-only"
						else "unavailable"} there.`,
					owner,
					shown
				)
			elseif member.threadSafety == "Unsafe" then
				report(node.indexLocation, node, `{owner}.{shown} cannot be read in parallel code.`, owner, shown)
			end
			return true
		end
		visitor.visit(statement :: any, v)
	end

	for _, statement in parallel.statements(root) do
		scan(statement)
	end

	return violations
end

return table.freeze({ name = name, lint = lint })

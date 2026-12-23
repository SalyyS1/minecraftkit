-- Checks for a member that the script's security context cannot access.

local api = require("@api")
local guarded = require("@util/guarded")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

local name = "restricted_security"

local CONTEXTS: { [string]: { string } } = {
	game = { "None" },
	plugin = { "None", "PluginSecurity" },
	commandbar = { "None", "PluginSecurity", "LocalUserSecurity" },
}

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)
	local contextName = (context.options.context :: string?) or "game"
	local allowedList = (context.options.allowed :: { string }?) or CONTEXTS[contextName] or CONTEXTS.game
	local allowed: { [string]: true } = {}
	for _, level in allowedList do
		allowed[level] = true
	end
	local probes = guarded.members(root)
	local assignTargets = writes.targets(root)
	local compoundTargets = writes.compoundTargets(root)

	local v = visitor.create()
	v.visitExprIndexName = function(node: syntax.CstExprIndexName)
		local receiver = resolver.classOf(node.expression)
		if not receiver then
			return true
		end
		local member, owner, canonical = api.findMember(receiver.className, node.index.text)
		if not member or not owner then
			return true
		end
		-- Reported by not_scriptable_member and assign_to_readonly, which say more than the security level does.
		if member.notScriptable or (assignTargets[node] and member.readOnly) then
			return true
		end
		if probes.body[node] or (probes.direct[node] and member.kind == api.MemberKind.Function) then
			return true
		end
		local shown = canonical or node.index.text
		-- A write needs the write level. A compound write (`x.p += 1`) reads first, so it needs the read level too, and
		-- the read level is not always covered by the write level.
		local level = if assignTargets[node] then member.writeSecurity or member.security else member.security
		if compoundTargets[node] and member.security and not allowed[member.security] then
			level = member.security
		end
		if level and not allowed[level] then
			table.insert(
				violations,
				violation(
					name,
					sourcepath,
					node.indexLocation,
					`{owner}.{shown} requires {level}, which {contextName} scripts don't have.`,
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

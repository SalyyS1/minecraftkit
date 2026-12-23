-- Checks for a call of an engine method with a number of arguments its signature does not allow.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "wrong_argument_count"

type Signature = { member: api.Member, owner: string, shown: string }

local function plural(count: number): string
	return if count == 1 then "1 argument" else `{count} arguments`
end

-- Every declaration the call could reach, or nil if any of them cannot be checked.
local function signaturesOf(receiver: resolve.Resolved, key: string): { Signature }?
	local found: { Signature } = {}
	local member, owner, canonical = api.findMember(receiver.className, key)
	if member and owner then
		table.insert(found, { member = member, owner = owner, shown = canonical or key })
	end
	if not receiver.exact then
		local alias = api.canonicalName(key)
		for _, descendant in api.descendants(receiver.className) do
			local members = (api.class(descendant) :: api.Class).members
			local declared = members[key] or members[alias]
			if declared then
				table.insert(
					found,
					{ member = declared, owner = descendant, shown = if members[key] then key else alias }
				)
			end
		end
	end
	if #found == 0 then
		return nil
	end
	for _, signature in found do
		local m = signature.member
		if m.kind ~= api.MemberKind.Function or m.argsUnchecked or not m.minArgs then
			return nil
		end
	end
	return found
end

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)
	local reportExtra = context.options.reportExtra == true
	local cache: { [string]: { Signature } | false } = {}

	local v = visitor.create()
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
		local cacheKey = `{receiver.className}|{receiver.exact}|{func.index.text}`
		local signatures = cache[cacheKey]
		if signatures == nil then
			signatures = signaturesOf(receiver, func.index.text) or false
			cache[cacheKey] = signatures
		end
		if not signatures then
			return true
		end

		local count = 0
		local last: syntax.CstExpr? = nil
		for _, arg in call.arguments do
			count += 1
			last = arg
		end
		local trailing = last ~= nil and (last.tag == "call" or last.tag == "vararg")
		local fixed = if trailing then count - 1 else count

		-- "few" or "many" if every declaration rejects the call the same way; nil otherwise.
		local verdict: string? = nil
		for i, signature in signatures do
			local m = signature.member
			local this: string? = nil
			if not trailing and count < (m.minArgs :: number) then
				this = "few"
			elseif reportExtra and m.maxArgs and fixed > m.maxArgs then
				this = "many"
			end
			if this == nil or (i > 1 and this ~= verdict) then
				return true
			end
			verdict = this
		end

		local first = signatures[1]
		local m = first.member
		local problem, severity
		if verdict == "few" then
			problem =
				`{first.owner}:{first.shown} needs at least {plural(m.minArgs :: number)}, but is called with {count}.`
			severity = "error"
		else
			problem =
				`{first.owner}:{first.shown} takes {plural(m.maxArgs :: number)}, but is called with {count}; the extra are ignored.`
			severity = "warning"
		end
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				func.indexLocation,
				problem,
				severity :: lintTypes.severity,
				api.classUrl(first.owner, first.shown)
			)
		)
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

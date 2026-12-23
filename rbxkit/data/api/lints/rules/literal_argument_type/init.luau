-- Checks for a literal passed to a method parameter that cannot take it.

local api = require("@api")
local declarations = require("@util/declarations")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local valuecheck = require("@util/valuecheck")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "literal_argument_type"

local function paramTypesOf(member: api.Member): string?
	return if member.kind == api.MemberKind.Function then member.paramTypes else nil
end

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)
	local cache: { [string]: { declarations.Declaration? } } = {}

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
		local entry = cache[cacheKey]
		if not entry then
			entry = { declarations.agreed(declarations.declarations(receiver, func.index.text), paramTypesOf) }
			cache[cacheKey] = entry
		end
		local declared = (entry :: { declarations.Declaration? })[1]
		if not declared then
			return true
		end

		local tokens = {}
		for token in (declared.member.paramTypes :: string):gmatch("[^,]+") do
			table.insert(tokens, token)
		end
		local position = 0
		for _, arg in call.arguments do
			position += 1
			local token = tokens[position]
			local lit = if token and token ~= "-" then literal.of(arg) else nil
			local verdict = if lit then valuecheck.check(token, lit, "argument") else nil
			if verdict then
				table.insert(
					violations,
					violation(
						name,
						sourcepath,
						arg.location,
						`{declared.owner}:{declared.shown} argument #{position}: {verdict.reason}.`,
						verdict.severity,
						api.classUrl(declared.owner, declared.shown)
					)
				)
			end
		end
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

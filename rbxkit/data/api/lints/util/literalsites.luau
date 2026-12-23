-- Every place a literal is stored in an engine property or passed to an engine method, with the type the
-- Full API dump gives that place. A rule reads the sites and decides what is wrong with them.
--
--   part.Size = v                     assign   (property valueType)
--   part:FindFirstChild("a", true)    argument (the method's paramTypes, one site per argument)
--
-- A site is reported only when the receiver resolves to an engine class and every declaration that call could
-- reach agrees on the type (see util/declarations). Properties that are read-only or not scriptable, and
-- lowercase names (`part.size = v` throws; prefer_canonical_case reports it), are not sites.

local api = require("@api")
local declarations = require("@util/declarations")
local literal = require("@util/literal")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

export type Site = {
	where: "assign" | "argument",
	-- The type token (see `typeToken` in src/api/build.luau) of the property or parameter.
	token: string,
	expr: syntax.CstExpr,
	lit: literal.Literal,
	owner: string,
	shown: string,
	-- An argument written without parentheses (`f"x"`), where only a string or table literal is allowed.
	parenless: boolean?,
}

local function valueTypeOf(member: api.Member): string?
	return if member.kind == api.MemberKind.Property
			and not member.readOnly
			and not member.notScriptable
		then member.valueType
		else nil
end

local function paramTypesOf(member: api.Member): string?
	return if member.kind == api.MemberKind.Function then member.paramTypes else nil
end

local function visitSites(root: syntax.CstStatBlock, resolver: resolve.Resolver, onSite: (Site) -> ())
	local cache: { [string]: { declarations.Declaration? } } = {}

	local v = visitor.create()
	v.visitStatAssign = function(node: syntax.CstStatAssign)
		for _, assigned in writes.assignments(node) do
			local var, value = assigned.target, assigned.value
			if not value or var.tag ~= "indexname" then
				continue
			end
			local target = var :: syntax.CstExprIndexName
			local lit = literal.of(value)
			local receiver = if lit and target.accessor.text == "." then resolver.classOf(target.expression) else nil
			if not lit or not receiver then
				continue
			end
			local declared = declarations.agreed(declarations.declarations(receiver, target.index.text), valueTypeOf)
			if declared and not declared.canonical then
				onSite({
					where = "assign",
					token = declared.member.valueType :: string,
					expr = value,
					lit = lit,
					owner = declared.owner,
					shown = declared.shown,
				})
			end
		end
		return true
	end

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
			if lit then
				onSite({
					where = "argument",
					token = token,
					expr = arg,
					lit = lit,
					owner = declared.owner,
					shown = declared.shown,
					parenless = call.openParens == nil,
				})
			end
		end
		return true
	end

	visitor.visit(root, v)
end

return table.freeze({ visit = visitSites })

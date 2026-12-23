-- Best-effort static inference of which engine class an expression holds,
-- using only syntax: no typechecker is available to lint rules.
--
-- Each result carries `exact`: true when the class is known precisely
-- (`Instance.new("Part")`, `game:GetService("Players")`, `workspace`), false
-- when it is only a lower bound (`p: BasePart`, `x.Parent`). Rules must treat a
-- member as valid on a non-exact receiver if *any* subclass declares it.
--
-- Locals are followed through their declaration only if never reassigned
-- anywhere in the file; anything else resolves to nil (unknown), which rules
-- must treat as "don't flag".

local api = require("@api")
local syntax = require("@std/syntax")
local visitor = require("@std/syntax/visitor")

export type Resolved = { className: string, exact: boolean }

export type Resolver = {
	classOf: (expr: syntax.CstExpr) -> Resolved?,
	-- The expression a local was declared with, when the file never assigns the local again. nil for anything else.
	initializerOf: (expr: syntax.CstExpr) -> syntax.CstExpr?,
	stringArg: (call: syntax.CstExprCall, index: number) -> string?,
}

local GLOBALS: { [string]: Resolved } = {
	game = { className = "DataModel", exact = true },
	workspace = { className = "Workspace", exact = true },
	plugin = { className = "Plugin", exact = true },
	script = { className = "LuaSourceContainer", exact = false },
}

-- Methods whose return class is named by their first string argument.
local CLASS_ARG_RETURNS: { [string]: boolean } = {
	-- value = whether the returned class is exact
	FindFirstChildOfClass = true,
	FindFirstAncestorOfClass = true,
	FindFirstChildWhichIsA = false,
	FindFirstAncestorWhichIsA = false,
	FindFirstDescendantWhichIsA = false,
}

local function stringValue(expr: syntax.CstExpr?): string?
	if expr and expr.tag == "string" then
		return (expr :: syntax.CstExprConstantString).value.text
	end
	return nil
end

-- `shadowed` holds the names the file declares with `type X = ...`; those are not engine classes even when
-- an engine class has the same name (`type StyleRule = { ... }`).
local function classFromType(annotation: syntax.CstType?, shadowed: { [string]: true }): string?
	if not annotation then
		return nil
	end
	if annotation.tag == "reference" then
		local ref = annotation :: syntax.CstTypeReference
		if not ref.prefix and not ref.parameters and not shadowed[ref.name.text] and api.class(ref.name.text) then
			return ref.name.text
		end
	elseif annotation.tag == "union" then
		-- `Part?` parses as a union of `Part` and an optional marker.
		local found: string? = nil
		for _, t in (annotation :: syntax.CstTypeUnion).types do
			if t.tag ~= "optional" then
				if found then
					return nil
				end
				found = classFromType(t, shadowed)
				if not found then
					return nil
				end
			end
		end
		return found
	elseif annotation.tag == "group" then
		return classFromType((annotation :: any).type, shadowed)
	end
	return nil
end

local function create(root: syntax.CstStatBlock): Resolver
	local initializers: { [syntax.CstLocal]: syntax.CstExpr } = {}
	local reassigned: { [syntax.CstLocal]: true } = {}
	local declaredTypes: { [string]: true } = {}

	local collector = visitor.create()
	collector.visitStatLocalDeclaration = function(node: syntax.CstStatLocal)
		local values = {}
		for _, v in node.values do
			table.insert(values, v)
		end
		local i = 0
		for _, var in node.variables do
			i += 1
			local value = values[i]
			-- A multi-value call in the last position spreads across the rest; skip those.
			if value and not (i == #values and i < #node.variables and value.tag == "call") then
				initializers[var] = value
			end
		end
		return true
	end
	collector.visitStatTypeAlias = function(node: syntax.CstStatTypeAlias)
		declaredTypes[node.name.text] = true
		return true
	end
	local function markAssigned(target: syntax.CstExpr)
		if target.tag == "local" then
			reassigned[(target :: syntax.CstExprLocal)["local"]] = true
		end
	end
	collector.visitStatAssign = function(node: syntax.CstStatAssign)
		for _, var in node.variables do
			markAssigned(var)
		end
		return true
	end
	collector.visitStatCompoundAssign = function(node: syntax.CstStatCompoundAssign)
		markAssigned(node.variable)
		return true
	end
	collector.visitStatFunction = function(node: syntax.CstStatFunction)
		-- `function name()` replaces the local, the same as an assignment.
		markAssigned(node.name)
		return true
	end
	visitor.visit(root, collector)

	local resolving: { [syntax.CstLocal]: true } = {}
	local memo: { [syntax.CstExpr]: Resolved | false } = {}

	local function stringArg(call: syntax.CstExprCall, index: number): string?
		local i = 0
		for _, arg in call.arguments do
			i += 1
			if i == index then
				return stringValue(arg)
			end
		end
		return nil
	end

	local classOf: (syntax.CstExpr) -> Resolved?

	local function resolveCall(call: syntax.CstExprCall): Resolved?
		if call.func.tag ~= "indexname" then
			return nil
		end
		local func = call.func :: syntax.CstExprIndexName
		local method = func.index.text

		if func.accessor.text == "." then
			if
				func.expression.tag == "global"
				and (func.expression :: syntax.CstExprGlobal).name.text == "Instance"
				and method == "new"
			then
				local className = stringArg(call, 1)
				if className and api.class(className) then
					return { className = className, exact = true }
				end
			end
			return nil
		end

		-- The engine accepts `getService`, but a member declared only in lowercase (`playerFromCharacter`)
		-- must still be found under the name as written.
		local canonicalMethod = api.canonicalName(method)
		local receiver = classOf(func.expression)
		if not receiver then
			return nil
		end

		if
			(canonicalMethod == "GetService" or canonicalMethod == "FindService")
			and api.isA(receiver.className, "ServiceProvider")
		then
			local className = stringArg(call, 1)
			local cls = className and api.class(className)
			if className and cls and (cls.service or not api.kindsKnown(className)) then
				return { className = className, exact = true }
			end
			return nil
		end

		local exactFromArg = CLASS_ARG_RETURNS[canonicalMethod]
		if exactFromArg ~= nil then
			local className = stringArg(call, 1)
			if className and api.class(className) then
				return { className = className, exact = exactFromArg }
			end
		end

		if canonicalMethod == "Clone" then
			return receiver
		end

		local member = api.findMember(receiver.className, method)
		if member and member.kind == api.MemberKind.Function and member.valueClass then
			return { className = member.valueClass, exact = false }
		end
		return nil
	end

	local function resolveIndex(index: syntax.CstExprIndexName): Resolved?
		local receiver = classOf(index.expression)
		if not receiver then
			return nil
		end
		local name = index.index.text
		local member = api.findMember(receiver.className, name)
		if member then
			if member.kind == api.MemberKind.Property and member.valueClass then
				return { className = member.valueClass, exact = false }
			end
			return nil
		end
		-- `game.Players` is a child lookup, but services are always parented to
		-- the DataModel under their class name.
		local cls = api.class(name)
		if cls and (cls.service or not api.kindsKnown(name)) and api.isA(receiver.className, "DataModel") then
			return { className = name, exact = true }
		end
		return nil
	end

	local function resolve(expr: syntax.CstExpr): Resolved?
		local tag = expr.tag
		if tag == "group" then
			return classOf((expr :: syntax.CstExprGroup).expression)
		elseif tag == "cast" then
			local className = classFromType((expr :: syntax.CstExprTypeAssertion).annotation, declaredTypes)
			return if className then { className = className, exact = false } else nil
		elseif tag == "global" then
			return GLOBALS[(expr :: syntax.CstExprGlobal).name.text]
		elseif tag == "local" then
			local binding = (expr :: syntax.CstExprLocal)["local"]
			local annotated = classFromType(binding.annotation, declaredTypes)
			if annotated then
				return { className = annotated, exact = false }
			end
			if reassigned[binding] or resolving[binding] then
				return nil
			end
			local init = initializers[binding]
			if not init then
				return nil
			end
			resolving[binding] = true
			local result = classOf(init)
			resolving[binding] = nil
			return result
		elseif tag == "call" then
			return resolveCall(expr :: syntax.CstExprCall)
		elseif tag == "indexname" then
			return resolveIndex(expr :: syntax.CstExprIndexName)
		end
		return nil
	end

	classOf = function(expr: syntax.CstExpr): Resolved?
		local cached = memo[expr]
		if cached ~= nil then
			return cached or nil
		end
		local result = resolve(expr)
		memo[expr] = result or false
		return result
	end

	local function initializerOf(expr: syntax.CstExpr): syntax.CstExpr?
		if expr.tag ~= "local" then
			return nil
		end
		local binding = (expr :: syntax.CstExprLocal)["local"]
		if reassigned[binding] then
			return nil
		end
		return initializers[binding]
	end

	return {
		classOf = classOf,
		initializerOf = initializerOf,
		stringArg = stringArg,
	}
end

local function member(receiver: Resolved, name: string, kind: api.MemberKind?, exactName: boolean?): api.Member?
	if receiver.exact then
		return (api.findMember(receiver.className, name, exactName))
	end
	return api.findMemberInHierarchy(receiver.className, name, kind, exactName)
end

return { create = create, stringValue = stringValue, member = member }

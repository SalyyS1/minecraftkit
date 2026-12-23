-- Checks for an engine method called with `.` instead of `:`.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "dot_method_call"

-- Expressions that are never an Instance.
local LITERAL_TAGS: { [string]: true } = {
	string = true,
	number = true,
	boolean = true,
	nil_ = true,
	table = true,
	["function"] = true,
	interpolatedstring = true,
	unary = true,
}

-- Parentheses and `:: T` do not change what a value is.
local unwrap = literal.unwrap

-- Datatype globals that produce or hold an Instance: `Instance.new("Part")`, `Content.fromObject(x).Object`,
-- `InstanceHandle.new(x):Get()`.
local INSTANCE_ROOTS: { [string]: true } = { Instance = true, Content = true, InstanceHandle = true }

-- `Vector3.new(...)`, `CFrame.identity`, `Enum.Material.Plastic`: rooted in a datatype or Enum global.
local function isDatatypeValue(expr: syntax.CstExpr): boolean
	local cursor = unwrap(expr)
	while true do
		if cursor.tag == "call" then
			cursor = unwrap((cursor :: syntax.CstExprCall).func)
		elseif cursor.tag == "indexname" then
			cursor = unwrap((cursor :: syntax.CstExprIndexName).expression)
		elseif cursor.tag == "global" then
			local global = (cursor :: syntax.CstExprGlobal).name.text
			return global == "Enum" or (api.datatype(global) ~= nil and not INSTANCE_ROOTS[global])
		else
			return false
		end
	end
end

local function cannotBeInstance(arg: syntax.CstExpr): boolean
	local inner = unwrap(arg)
	return LITERAL_TAGS[if inner.tag == "nil" then "nil_" else inner.tag] == true or isDatatypeValue(inner)
end

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)

	local v = visitor.create()
	v.visitExprCall = function(call: syntax.CstExprCall)
		if call.func.tag ~= "indexname" then
			return true
		end
		local func = call.func :: syntax.CstExprIndexName
		if func.accessor.text ~= "." then
			return true
		end
		local receiver = resolver.classOf(func.expression)
		if not receiver then
			return true
		end
		local key = func.index.text
		local member, owner, canonical = api.findMember(receiver.className, key)
		local shown = canonical or key
		-- A receiver known only as a lower bound may be a subclass that declares the method (`p: BasePart`).
		-- Every declaration must be a method, or the name is something else on some subclass.
		if not member and not receiver.exact then
			local alias = api.canonicalName(key)
			for _, descendant in api.descendants(receiver.className) do
				local members = (api.class(descendant) :: api.Class).members
				local declared = members[key] or members[alias]
				if declared then
					if declared.kind ~= api.MemberKind.Function then
						return true
					end
					if not member then
						member, owner, shown = declared, descendant, if members[key] then key else alias
					end
				end
			end
		end
		if not member or not owner or member.kind ~= api.MemberKind.Function then
			return true
		end

		local first: syntax.CstExpr? = nil
		for _, arg in call.arguments do
			first = arg
			break
		end
		if first and not cannotBeInstance(first) then
			return true
		end

		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				func.indexLocation,
				`{owner}.{shown} is a method; call it with ':' (it throws "Expected ':' not '.'").`,
				"error",
				api.classUrl(owner, shown),
				{ location = func.accessor.location, fix = ":" }
			)
		)
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

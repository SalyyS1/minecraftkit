-- Checks for a `Changed` callback that only acts on one property by name.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "changed_event_single_property"

local function watchedProperty(callback: syntax.CstExprFunction): string?
	local parameter: syntax.CstLocal? = nil
	for _, candidate in callback.parameters do
		parameter = candidate
		break
	end
	local statements: { syntax.CstStat } = {}
	for _, statement in callback.body.statements do
		table.insert(statements, statement)
	end
	if not parameter or #statements ~= 1 or statements[1].tag ~= "conditional" then
		return nil
	end
	local branch = statements[1] :: syntax.CstStatIf
	if #branch.elseifs > 0 or branch.elseBlock then
		return nil
	end

	local condition = literal.unwrap(branch.condition)
	if condition.tag ~= "binary" or (condition :: syntax.CstExprBinary).operator.text ~= "==" then
		return nil
	end
	local binary = condition :: syntax.CstExprBinary
	for _, pair in { { binary.lhsOperand, binary.rhsOperand }, { binary.rhsOperand, binary.lhsOperand } } do
		local operand = literal.unwrap(pair[1])
		local value = literal.of(pair[2])
		if
			operand.tag == "local"
			and (operand :: syntax.CstExprLocal)["local"] == parameter
			and value
			and value.kind == "string"
		then
			return value.text
		end
	end
	return nil
end

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)

	local function passesPropertyName(receiver: resolve.Resolved): boolean
		local member, owner = api.findMember(receiver.className, "Changed")
		if not member or owner ~= "Object" then
			return false
		end
		if not receiver.exact then
			for _, descendant in api.descendants(receiver.className) do
				if (api.class(descendant) :: api.Class).members.Changed then
					return false
				end
			end
		end
		return true
	end

	-- `Changed` passes canonical names, so a misspelling never acts and the suggested call would throw.
	local function isProperty(receiver: resolve.Resolved, property: string): boolean
		local member = resolve.member(receiver, property, api.MemberKind.Property, true)
		return member ~= nil and member.kind == api.MemberKind.Property
	end

	local v = visitor.create()
	v.visitTypeTypeof = function()
		return false
	end
	v.visitExprCall = function(call: syntax.CstExprCall)
		if call.func.tag ~= "indexname" then
			return true
		end
		local connect = call.func :: syntax.CstExprIndexName
		if connect.accessor.text ~= ":" or api.canonicalName(connect.index.text) ~= "Connect" then
			return true
		end
		if connect.expression.tag ~= "indexname" then
			return true
		end
		local changed = connect.expression :: syntax.CstExprIndexName
		if changed.accessor.text ~= "." or api.canonicalName(changed.index.text) ~= "Changed" then
			return true
		end

		local callback: syntax.CstExpr? = nil
		local count = 0
		for _, argument in call.arguments do
			count += 1
			callback = argument
		end
		if count ~= 1 or not callback or callback.tag ~= "function" then
			return true
		end
		local property = watchedProperty(callback :: syntax.CstExprFunction)
		if not property then
			return true
		end
		local receiver = resolver.classOf(changed.expression)
		if not receiver or not passesPropertyName(receiver) or not isProperty(receiver, property) then
			return true
		end

		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				changed.indexLocation,
				`Changed fires for every property change, but this callback only acts on "{property}". Use GetPropertyChangedSignal("{property}") instead.`,
				"info",
				api.classUrl("Object", "GetPropertyChangedSignal")
			)
		)
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

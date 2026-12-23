-- Checks that a member accessed on an engine class exists.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local path = require("@std/path")
local resolve = require("@util/resolve")
local suggest = require("@util/suggest")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

local name = "unknown_member"

-- Below this length a single-edit "typo" match is too likely to be a real child name.
local MIN_TYPO_LENGTH = 6

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)
	local assignTargets = writes.targets(root)

	local function namesOfKind(className: string, kind: api.MemberKind?): { string }
		local names = {}
		for _, memberName in api.memberNames(className) do
			local member = api.findMember(className, memberName) :: api.Member
			if not kind or member.kind == kind then
				table.insert(names, memberName)
			end
		end
		return names
	end

	local function report(
		location: syntax.Span,
		fixSpan: syntax.Span,
		message: string,
		severity: lintTypes.severity,
		className: string,
		suggestion: string?,
		certain: boolean?
	)
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				location,
				if suggestion then `{message} Did you mean '{suggestion}'?` else message,
				severity,
				api.classUrl(className, suggestion),
				if suggestion and certain then { location = fixSpan, fix = suggestion } else nil
			)
		)
	end

	local v = visitor.create()
	v.visitExprIndexName = function(node: syntax.CstExprIndexName)
		local receiver = resolver.classOf(node.expression)
		if not receiver then
			return true
		end
		local key = node.index.text
		local className = receiver.className
		local member = resolve.member(receiver, key, if node.accessor.text == ":" then api.MemberKind.Function else nil)

		if node.accessor.text == ":" then
			if not member then
				report(
					node.indexLocation,
					node.index.location,
					`'{key}' is not a method of {className}.`,
					"error",
					className,
					suggest(key, namesOfKind(className, api.MemberKind.Function))
				)
			elseif member.kind ~= api.MemberKind.Function then
				report(
					node.indexLocation,
					node.index.location,
					`'{key}' is {if member.kind == api.MemberKind.Event then "an" else "a"} {member.kind:lower()} of {className}, not a method.`,
					"error",
					className
				)
			end
		elseif not member then
			local cls = api.class(key)
			if cls and (cls.service or not api.kindsKnown(key)) and api.isA(className, "DataModel") then
				return true
			end
			local suggestion, certain = suggest(key, namesOfKind(className))
			if assignTargets[node] then
				report(
					node.indexLocation,
					node.index.location,
					`'{key}' is not a property of {className}.`,
					"error",
					className,
					suggestion,
					certain
				)
			elseif suggestion and (suggestion:lower() == key:lower() or #key >= MIN_TYPO_LENGTH) then
				report(
					node.indexLocation,
					node.index.location,
					`'{key}' is not a member of {className}; if it is a child, prefer FindFirstChild/WaitForChild.`,
					"warning",
					className,
					suggestion,
					certain
				)
			end
		end
		return true
	end

	v.visitExprCall = function(call: syntax.CstExprCall)
		if call.func.tag ~= "indexname" then
			return true
		end
		local func = call.func :: syntax.CstExprIndexName
		if func.accessor.text ~= ":" or api.canonicalName(func.index.text) ~= "GetPropertyChangedSignal" then
			return true
		end
		local receiver = resolver.classOf(func.expression)
		local arg: syntax.CstExpr? = nil
		for _, a in call.arguments do
			arg = a
			break
		end
		if not receiver or not arg or arg.tag ~= "string" then
			return true
		end
		local str = arg :: syntax.CstExprConstantString
		-- A property name is a string the engine looks up as is: it rejects `"anchored"`.
		local member = resolve.member(receiver, str.value.text, api.MemberKind.Property, true)
		if not member or member.kind ~= api.MemberKind.Property then
			report(
				str.location,
				literal.contentSpan(str),
				`'{str.value.text}' is not a property of {receiver.className}.`,
				"error",
				receiver.className,
				suggest(str.value.text, namesOfKind(receiver.className, api.MemberKind.Property))
			)
		end
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

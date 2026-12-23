-- Checks that a class name passed as a string names a real class of the right kind.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local path = require("@std/path")
local resolve = require("@util/resolve")
local suggest = require("@util/suggest")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "invalid_class_name"

local CLASS_NAME_METHODS: { [string]: true } = {
	IsA = true,
	FindFirstChildOfClass = true,
	FindFirstChildWhichIsA = true,
	FindFirstAncestorOfClass = true,
	FindFirstAncestorWhichIsA = true,
	FindFirstDescendantWhichIsA = true,
}

local function firstArg(call: syntax.CstExprCall): syntax.CstExprConstantString?
	for _, arg in call.arguments do
		return if arg.tag == "string" then arg :: syntax.CstExprConstantString else nil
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

	local function report(arg: syntax.CstExprConstantString, message: string, candidates: { string }?)
		local className = arg.value.text
		local suggestion, certain = nil, false
		if candidates then
			suggestion, certain = suggest(className, candidates)
		end
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				arg.location,
				if suggestion then `{message} Did you mean '{suggestion}'?` else message,
				"error",
				api.classUrl(suggestion or className),
				if suggestion and certain then { location = literal.contentSpan(arg), fix = suggestion } else nil
			)
		)
	end

	local function checkExists(arg: syntax.CstExprConstantString): boolean
		if api.class(arg.value.text) then
			return true
		end
		report(arg, `'{arg.value.text}' is not a class.`, api.classNames())
		return false
	end

	local v = visitor.create()
	v.visitExprCall = function(call: syntax.CstExprCall)
		if call.func.tag ~= "indexname" then
			return true
		end
		local func = call.func :: syntax.CstExprIndexName
		local method = func.index.text
		local arg = firstArg(call)
		if not arg then
			return true
		end

		if func.accessor.text == "." then
			local isInstanceNew = func.expression.tag == "global"
				and (func.expression :: syntax.CstExprGlobal).name.text == "Instance"
				and method == "new"
			if isInstanceNew and checkExists(arg) then
				local cls = api.class(arg.value.text) :: api.Class
				if api.kindsKnown(arg.value.text) and (cls.service or cls.notCreatable) then
					report(
						arg,
						`'{arg.value.text}' cannot be created with Instance.new{if cls.service
							then "; it is a service, use game:GetService()"
							else ""}.`
					)
				end
			end
			return true
		end

		method = api.canonicalName(method)
		local receiver = resolver.classOf(func.expression)
		if not receiver then
			return true
		end

		if method == "FindService" and api.isA(receiver.className, "ServiceProvider") then
			-- FindService on a non-service is a legitimate way to get nil.
			checkExists(arg)
		elseif method == "GetService" and api.isA(receiver.className, "ServiceProvider") then
			if
				checkExists(arg)
				and api.kindsKnown(arg.value.text)
				and not (api.class(arg.value.text) :: api.Class).service
			then
				local services = {}
				for _, className in api.classNames() do
					if (api.class(className) :: api.Class).service then
						table.insert(services, className)
					end
				end
				report(arg, `'{arg.value.text}' is not a service.`, services)
			end
		elseif CLASS_NAME_METHODS[method] and api.isA(receiver.className, "Instance") then
			checkExists(arg)
		end
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

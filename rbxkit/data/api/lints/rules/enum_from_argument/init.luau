-- Checks the argument of `Enum.X:FromName` and `Enum.X:FromValue`.

local api = require("@api")
local calls = require("@util/calls")
local datatypeCall = require("@util/datatype_call")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local path = require("@std/path")
local suggest = require("@util/suggest")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "enum_from_argument"

local EXPECTED = { FromName = "string", FromValue = "number" }

local function enumNameOf(expr: syntax.CstExpr): string?
	local inner = literal.unwrap(expr)
	if inner.tag ~= "indexname" then
		return nil
	end
	local parent = inner :: syntax.CstExprIndexName
	if parent.accessor.text ~= "." then
		return nil
	end
	local base = literal.unwrap(parent.expression)
	if base.tag ~= "global" or (base :: syntax.CstExprGlobal).name.text ~= "Enum" then
		return nil
	end
	return parent.index.text
end

local function given(lit: literal.Literal): string
	if lit.kind == "nil" then
		return "nil"
	end
	return if lit.kind == "table" then "a table" else `a {lit.kind}`
end

-- Nil when any item has no value recorded, so a number is not reported as unknown just because the data is incomplete.
local function itemValues(items: { [string]: api.EnumItem }): { [number]: true }?
	local found: { [number]: true } = {}
	for _, item in items do
		if item.value == nil then
			return nil
		end
		found[item.value] = true
	end
	return if next(found) then found else nil
end

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local values: { [string]: { [number]: true }? } = {}

	local function valuesOf(enumName: string, items: { [string]: api.EnumItem }): { [number]: true }?
		if values[enumName] == nil then
			values[enumName] = itemValues(items)
		end
		return values[enumName]
	end

	local v = visitor.create()
	v.visitTypeTypeof = function()
		return false
	end
	v.visitExprCall = function(call: syntax.CstExprCall)
		if call.func.tag ~= "indexname" then
			return true
		end
		local func = call.func :: syntax.CstExprIndexName
		if func.accessor.text ~= ":" then
			return true
		end
		local expected = EXPECTED[func.index.text]
		local enumName = enumNameOf(func.expression)
		local items = if enumName then api.enum(enumName) else nil
		if not expected or not enumName or not items then
			return true
		end

		local args = calls.args(call)
		if #args == 0 then
			table.insert(
				violations,
				violation(
					name,
					sourcepath,
					func.indexLocation,
					`Enum.{enumName}:{func.index.text} needs a {expected} argument.`,
					"error",
					api.enumUrl(enumName)
				)
			)
			return true
		end
		if calls.mayExpand(args) and #args == 1 then
			return true
		end

		local arg = args[1]
		local number = datatypeCall.numberValue(arg)
		local lit = literal.of(arg)
		if number == nil and not lit then
			return true
		end
		local isString = lit ~= nil and lit.kind == "string"
		local isNumber = number ~= nil
		if (expected == "string" and not isString) or (expected == "number" and not isNumber) then
			local what = if isNumber then "a number" elseif lit then given(lit) else "a number"
			table.insert(
				violations,
				violation(
					name,
					sourcepath,
					arg.location,
					`Enum.{enumName}:{func.index.text} needs a {expected}, and this argument is {what}.`,
					"error",
					api.enumUrl(enumName)
				)
			)
			return true
		end

		if isString then
			local text = (lit :: literal.Literal).text :: string
			if items[text] == nil then
				local suggestion, certain = suggest(text, api.keys(items))
				local inner = literal.unwrap(arg)
				table.insert(
					violations,
					violation(
						name,
						sourcepath,
						arg.location,
						`Enum.{enumName}:FromName("{text}") returns nil, because '{text}' is not an item.{if suggestion
							then ` Did you mean '{suggestion}'?`
							else ""}`,
						"warning",
						api.enumUrl(enumName),
						if suggestion
								and certain
								and inner.tag == "string"
							then {
								location = literal.contentSpan(inner :: syntax.CstExprConstantString),
								fix = suggestion,
							}
							else nil
					)
				)
			end
		else
			local known = valuesOf(enumName, items)
			if known and not known[number :: number] then
				table.insert(
					violations,
					violation(
						name,
						sourcepath,
						arg.location,
						`Enum.{enumName}:FromValue({number}) returns nil, because no item has that value.`,
						"warning",
						api.enumUrl(enumName)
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

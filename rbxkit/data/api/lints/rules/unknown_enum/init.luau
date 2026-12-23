-- Checks that `Enum.Foo` names an enum and that `Enum.Foo.Bar` names one of its items.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local suggest = require("@util/suggest")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "unknown_enum"

local function isEnumGlobal(expr: syntax.CstExpr): boolean
	return expr.tag == "global" and (expr :: syntax.CstExprGlobal).name.text == "Enum"
end

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}

	local function report(node: syntax.CstExprIndexName, message: string, target: string, candidates: { string })
		local suggestion, certain = suggest(node.index.text, candidates)
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				node.indexLocation,
				if suggestion then `{message} Did you mean '{suggestion}'?` else message,
				"error",
				target,
				if suggestion and certain then { location = node.index.location, fix = suggestion } else nil
			)
		)
	end

	local v = visitor.create()
	v.visitExprIndexName = function(node: syntax.CstExprIndexName)
		local key = node.index.text
		if isEnumGlobal(node.expression) then
			if node.accessor.text == "." and not api.enum(key) then
				report(
					node,
					`'{key}' is not an Enum.`,
					"https://create.roblox.com/docs/reference/engine/enums",
					api.enumNames()
				)
			end
		elseif node.expression.tag == "indexname" then
			local parent = node.expression :: syntax.CstExprIndexName
			local enumName = parent.index.text
			local items = isEnumGlobal(parent.expression) and parent.accessor.text == "." and api.enum(enumName)
			if items then
				if node.accessor.text == ":" then
					if not api.ENUM_METHODS[key] then
						report(
							node,
							`'{key}' is not a method of Enum.{enumName}.`,
							api.enumUrl(enumName),
							api.keys(api.ENUM_METHODS)
						)
					end
				elseif not items[key] then
					report(node, `'{key}' is not an item of Enum.{enumName}.`, api.enumUrl(enumName), api.keys(items))
				end
			end
		end
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

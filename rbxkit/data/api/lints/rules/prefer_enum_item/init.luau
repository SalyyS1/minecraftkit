-- Checks for an enum item written as a string where the engine takes the enum.

local api = require("@api")
local lintTypes = require("@std/commands/lint/types")
local literalsites = require("@util/literalsites")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visitor = require("@std/syntax/visitor")

local name = "prefer_enum_item"

local RESERVED: { [string]: true } = {}
for word in
	("and break do else elseif end false for function if in local nil not or repeat return then true until while continue export type"):gmatch(
		"%S+"
	)
do
	RESERVED[word] = true
end

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)

	-- A local named `Enum` could take the place of the global in the fix, so no fix is offered then.
	local enumShadowed = false
	local locals = visitor.create()
	locals.visitLocal = function(node: syntax.CstLocal)
		-- The implicit `self` of `function C:method()` has no name token.
		if node.name and node.name.text == "Enum" then
			enumShadowed = true
		end
		return true
	end
	visitor.visit(root, locals)

	literalsites.visit(root, resolver, function(site: literalsites.Site)
		local token = if site.token:sub(-1) == "?" then site.token:sub(1, -2) else site.token
		if token:sub(1, 5) ~= "Enum." or site.lit.kind ~= "string" then
			return
		end
		local enumName = token:sub(6)
		local itemName = site.lit.text :: string
		local items = api.enum(enumName)
		local item = if items then items[itemName] else nil
		if not item or item.deprecated then
			return
		end

		local replacement = `Enum.{enumName}.{itemName}`
		local fix = nil
		if not enumShadowed and itemName:match("^[%a_][%w_]*$") and not RESERVED[itemName] then
			fix = { location = site.expr.location, fix = if site.parenless then `({replacement})` else replacement }
		end
		local subject = if site.where == "assign" then `{site.owner}.{site.shown}` else `{site.owner}:{site.shown}`
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				site.expr.location,
				`{subject} accepts the item name "{itemName}" as a string, but the standard form is {replacement}.`,
				"info",
				api.enumUrl(enumName),
				fix
			)
		)
	end)

	return violations
end

return table.freeze({ name = name, lint = lint })

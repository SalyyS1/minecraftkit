-- Checks for a service read as a child of `game` instead of through `game:GetService`.

local api = require("@api")
local datatypeCall = require("@util/datatype_call")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local parallel = require("@util/parallel")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visit = require("@util/visit")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

local name = "service_via_dot"

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}

	local allowed: { [string]: true } = {}
	local option = context.options.allow
	if type(option) == "table" then
		for _, service in option :: { unknown } do
			if type(service) == "string" then
				allowed[service] = true
			end
		end
	end

	-- Reads in a parallel phase. A nested function runs later, in an unknown phase, so it is not part of it.
	local parallelReads: { [syntax.CstExpr]: true } = {}
	for _, statement in parallel.statements(root) do
		local scan = visit.skipFunctions(visitor.create())
		scan.visitExprIndexName = function(node: syntax.CstExprIndexName)
			parallelReads[node] = true
			return true
		end
		scan.visitExprIndexExpr = function(node: syntax.CstExprIndexExpr)
			parallelReads[node] = true
			return true
		end
		visitor.visit(statement :: any, scan)
	end

	local resolver = resolve.create(root)
	-- True for `game` itself (in parentheses or not) and a never-reassigned local that holds it (`local DataModel = game`).
	local function isDataModel(expr: syntax.CstExpr): boolean
		local inner = literal.unwrap(expr)
		if inner.tag == "global" then
			return (inner :: syntax.CstExprGlobal).name.text == "game"
		elseif inner.tag == "local" then
			local held = resolver.initializerOf(inner)
			return held ~= nil and isDataModel(held)
		end
		return false
	end

	-- The text to call `GetService` on when `base` is the DataModel: `game`, or the name of the local that holds it.
	local function dataModelName(base: syntax.CstExpr): string?
		if not isDataModel(base) then
			return nil
		end
		local inner = literal.unwrap(base)
		if inner.tag == "local" then
			local binding = (inner :: syntax.CstExprLocal)["local"]
			return if binding.name then binding.name.text else nil
		end
		return "game"
	end

	local function isAny(annotation: syntax.CstType): boolean
		return annotation.tag == "reference"
			and not (annotation :: syntax.CstTypeReference).prefix
			and (annotation :: syntax.CstTypeReference).name.text == "any"
	end

	local function hasGetService(annotation: syntax.CstType): boolean
		return isAny(annotation)
			or (
				annotation.tag == "reference"
				and not (annotation :: syntax.CstTypeReference).prefix
				and (annotation :: syntax.CstTypeReference).name.text == "DataModel"
			)
	end

	-- True when every local in the chain from `expr` to `game` keeps a type `GetService` can be called on: no annotation
	-- or cast on the way but `any` or `DataModel` (`local dm: Instance = game` has no `GetService` in strict code).
	local function aliasKeepsType(expr: syntax.CstExpr): boolean
		local cursor = expr
		while cursor.tag == "group" or cursor.tag == "cast" do
			if cursor.tag == "cast" then
				if not hasGetService((cursor :: syntax.CstExprTypeAssertion).annotation) then
					return false
				end
				cursor = (cursor :: syntax.CstExprTypeAssertion).operand
			else
				cursor = (cursor :: syntax.CstExprGroup).expression
			end
		end
		if cursor.tag ~= "local" then
			return true
		end
		local annotation = (cursor :: syntax.CstExprLocal)["local"].annotation
		if annotation and not hasGetService(annotation) then
			return false
		end
		local held = resolver.initializerOf(cursor)
		return held ~= nil and aliasKeepsType(held)
	end

	-- How the fix keeps the type `base` was cast to: `(game :: any).CoreGui.RobloxGui` must stay `any`, or a strict
	-- script stops type-checking, so the fix casts the call instead. Returns false for a cast to any other type, whose
	-- meaning on the service the rule cannot know, so it offers no fix there.
	local function keepCast(base: syntax.CstExpr, call: string): string | false
		local toAny = false
		local cursor = base
		while cursor.tag == "group" or cursor.tag == "cast" do
			if cursor.tag == "cast" then
				if not isAny((cursor :: syntax.CstExprTypeAssertion).annotation) then
					return false
				end
				toAny = true
				cursor = (cursor :: syntax.CstExprTypeAssertion).operand
			else
				cursor = (cursor :: syntax.CstExprGroup).expression
			end
		end
		return if toAny then `({call} :: any)` else call
	end

	-- Includes every `.` link of a function statement's name (`function game.A.B.c()`), which is part of the name, not a read.
	local written = writes.targets(root, true)

	-- Reports `node`, a read of `service` off `base`, when `base` is the DataModel and `service` a service class.
	-- `shown` is how the read is written in the message: `.Players` or `["Players"]`.
	local function check(
		node: syntax.CstExpr,
		last: syntax.CstToken<string>,
		base: syntax.CstExpr,
		service: string,
		shown: string
	)
		if written[node] or parallelReads[node] then
			return
		end
		local receiver = dataModelName(base)
		if not receiver then
			return
		end
		local cls = api.class(service)
		if not cls or cls.service ~= true or allowed[service] then
			return
		end
		-- `game.Workspace` and `game.RunService` are properties of DataModel, so there is no child lookup to go wrong.
		local member = api.findMember("DataModel", service)
		if member and member.kind == api.MemberKind.Property then
			return
		end

		local call = `{receiver}:GetService("{service}")`
		local fix = keepCast(base, call)
		-- The fix rebuilds the whole read, so a comment inside it would be lost.
		if not aliasKeepsType(literal.unwrap(base)) or datatypeCall.hasCommentIn(node, last) then
			fix = false
		end
		table.insert(
			violations,
			violation(
				name,
				sourcepath,
				node.location,
				`{receiver}{shown} looks up a child of the DataModel by name, so it errors if the service has not been created yet and does not find it if it was renamed. Use {call}.`,
				"info",
				api.classUrl(service),
				if fix then { location = node.location, fix = fix } else nil
			)
		)
	end

	local v = visitor.create()
	v.visitExprIndexName = function(indexed: syntax.CstExprIndexName)
		if indexed.accessor.text == "." then
			check(indexed, indexed.index, indexed.expression, indexed.index.text, `.{indexed.index.text}`)
		end
		return true
	end
	v.visitExprIndexExpr = function(indexed: syntax.CstExprIndexExpr)
		local key = literal.unwrap(indexed.index)
		if key.tag == "string" then
			local service = (key :: syntax.CstExprConstantString).value.text
			check(indexed, indexed.closeBrackets, indexed.expression, service, `["{service}"]`)
		end
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

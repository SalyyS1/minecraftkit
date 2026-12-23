-- Checks for a call that yields, inside a function the engine runs where yielding is not allowed.

local api = require("@api")
local calls = require("@util/calls")
local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visit = require("@util/visit")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

local name = "yield_in_unyieldable"

-- Every metamethod but __call and __namecall, which are the engine's own call paths and do yield.
local UNYIELDABLE_METAMETHODS: { [string]: true } = {
	__index = true,
	__newindex = true,
	__len = true,
	__tostring = true,
	__concat = true,
	__unm = true,
	__add = true,
	__sub = true,
	__mul = true,
	__div = true,
	__mod = true,
	__pow = true,
	__idiv = true,
	__eq = true,
	__lt = true,
	__le = true,
	__iter = true,
}

-- `wait`, `task.wait`, `coroutine.yield`: calls that always suspend the thread.
local function alwaysYields(call: syntax.CstExprCall): string?
	local func = call.func
	if func.tag == "global" and (func :: syntax.CstExprGlobal).name.text == "wait" then
		return "wait"
	end
	if func.tag ~= "indexname" then
		return nil
	end
	local indexed = func :: syntax.CstExprIndexName
	if indexed.accessor.text ~= "." or indexed.expression.tag ~= "global" then
		return nil
	end
	local library = (indexed.expression :: syntax.CstExprGlobal).name.text
	local fname = indexed.index.text
	if (library == "task" and fname == "wait") or (library == "coroutine" and fname == "yield") then
		return `{library}.{fname}`
	end
	return nil
end

-- The name a field is written with, for `.name`, `["name"]` and `name =`; nil for any other key.
local function fieldName(key: syntax.CstExpr | syntax.Token | nil): string?
	if key and (key :: any).tag == "string" then
		return (key :: any).value.text :: string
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

	local function report(location: syntax.Span, message: string, severity: lintTypes.severity, target: string?)
		table.insert(violations, violation(name, sourcepath, location, message, severity, target))
	end

	-- Reports each yielding call written directly in `fn`. `where` completes "... in <where>".
	local function scan(fn: syntax.CstExprFunction, where: string)
		local v = visit.skipFunctions(visitor.create())
		v.visitExprCall = function(call: syntax.CstExprCall)
			local library = alwaysYields(call)
			if library then
				report(call.func.location, `{library}() yields, which throws in {where}.`, "error", nil)
				return true
			end
			if call.func.tag ~= "indexname" then
				return true
			end
			local func = call.func :: syntax.CstExprIndexName
			if func.accessor.text ~= ":" then
				return true
			end

			-- `part.Touched:Wait()`: the receiver is an event member of a known class.
			if func.index.text == "Wait" and func.expression.tag == "indexname" then
				local event = func.expression :: syntax.CstExprIndexName
				local receiver = resolver.classOf(event.expression)
				if receiver then
					local member, owner, canonical = api.findMember(receiver.className, event.index.text)
					if member and owner and member.kind == api.MemberKind.Event then
						report(
							func.indexLocation,
							`{owner}.{canonical or event.index.text}:Wait() yields, which throws in {where}.`,
							"error",
							api.classUrl(owner, canonical or event.index.text)
						)
						return true
					end
				end
			end

			local receiver = resolver.classOf(func.expression)
			if receiver then
				local member, owner, canonical = api.findMember(receiver.className, func.index.text)
				if member and owner and member.kind == api.MemberKind.Function and member.yields then
					report(
						func.indexLocation,
						`{owner}:{canonical or func.index.text} can yield, which throws in {where}.`,
						"warning",
						api.classUrl(owner, canonical or func.index.text)
					)
				end
			end
			return true
		end
		visitor.visit(fn.body :: any, v)
	end

	local v = visitor.create()
	v.visitExprCall = function(call: syntax.CstExprCall)
		local func = call.func
		if func.tag ~= "indexname" then
			return true
		end
		local indexed = func :: syntax.CstExprIndexName
		local fname = indexed.index.text
		local args = calls.args(call)

		local fnArg: syntax.CstExpr? = nil
		local where = ""
		if indexed.accessor.text == "." and indexed.expression.tag == "global" then
			local library = (indexed.expression :: syntax.CstExprGlobal).name.text
			if library == "table" and fname == "sort" then
				fnArg, where = args[2], "a table.sort comparator"
			elseif library == "string" and fname == "gsub" then
				fnArg, where = args[3], "a string.gsub callback"
			end
		elseif indexed.accessor.text == ":" and fname == "gsub" then
			fnArg, where = args[2], "a string.gsub callback"
		end
		if fnArg and fnArg.tag == "function" then
			scan(fnArg :: syntax.CstExprFunction, where)
		end
		return true
	end

	-- `{ __index = function() ... end }`: any table constructor, since a metatable is rarely recognizable.
	v.visitExprTable = function(node: syntax.CstExprTable)
		for _, item in node.entries do
			local key: string? = nil
			if item.kind == "record" then
				key = ((item :: syntax.CstTableExprRecordItem).key :: any).text
			elseif item.kind == "general" then
				key = fieldName((item :: syntax.CstTableExprGeneralItem).key :: any)
			end
			local value = (item :: any).value :: syntax.CstExpr
			if key and UNYIELDABLE_METAMETHODS[key] and value.tag == "function" then
				scan(value :: syntax.CstExprFunction, `the {key} metamethod`)
			end
		end
		return true
	end

	-- `Class.__index = function() ... end` and `Class["__index"] = function() ... end`
	v.visitStatAssign = function(node: syntax.CstStatAssign)
		for _, assigned in writes.assignments(node) do
			local var, value = assigned.target, assigned.value
			if value and value.tag == "function" then
				local key: string? = nil
				if var.tag == "indexname" then
					key = (var :: syntax.CstExprIndexName).index.text
				elseif var.tag == "index" then
					key = fieldName((var :: any).index)
				end
				if key and UNYIELDABLE_METAMETHODS[key] then
					scan(value :: syntax.CstExprFunction, `the {key} metamethod`)
				end
			end
		end
		return true
	end

	-- `function Class.__tostring(self) ... end` and `function Class:__len() ... end`
	v.visitStatFunction = function(node: syntax.CstStatFunction)
		if node.name.tag == "indexname" then
			local key = (node.name :: syntax.CstExprIndexName).index.text
			if UNYIELDABLE_METAMETHODS[key] then
				scan(node.func, `the {key} metamethod`)
			end
		end
		return true
	end

	-- `for x in function() ... end do`
	v.visitStatForIn = function(node: syntax.CstStatForIn)
		for _, value in node.values do
			if value.tag == "function" then
				scan(value :: syntax.CstExprFunction, "a generic-for iterator function")
			end
			break
		end
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

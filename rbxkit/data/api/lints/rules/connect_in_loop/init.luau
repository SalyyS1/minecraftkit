-- Checks for an engine event connected on every iteration of a loop, with the connection thrown away.

local api = require("@api")
local calls = require("@util/calls")
local datatypeCall = require("@util/datatype_call")
local lintTypes = require("@std/commands/lint/types")
local literal = require("@util/literal")
local path = require("@std/path")
local resolve = require("@util/resolve")
local syntax = require("@std/syntax")
local violation = require("@util/violation")
local visit = require("@util/visit")
local visitor = require("@std/syntax/visitor")
local writes = require("@util/writes")

local name = "connect_in_loop"

local CONNECT_METHODS: { [string]: true } = { Connect = true, ConnectParallel = true }

-- Services are the one lookup that returns the same instance on every call.
local SERVICE_METHODS: { [string]: true } = { GetService = true, FindService = true }

local SIGNAL_METHODS: { [string]: true } = { GetPropertyChangedSignal = true, GetAttributeChangedSignal = true }

local CONSTANT_TAGS: { [string]: true } = { string = true, number = true, boolean = true, ["nil"] = true }

-- Globals the engine defines and no script reassigns; any other global may be set from another file.
local ENGINE_GLOBALS: { [string]: true } = { game = true, workspace = true, script = true, plugin = true }

-- What a loop makes new on each pass or a file assigns: a local's `CstLocal`, a global's name, or `VARARGS`.
type Marks = { [any]: true }

-- Marks the `...` of a function the loop calls, which is new on each call. No global can have this name.
local VARARGS = "..."

-- The loop a function body is checked for: the function's name, what that loop makes new, and whether the call is under
-- a condition the loop could not judge.
type Caller = { name: string, changing: Marks, unjudged: boolean }

-- Parentheses and `:: T` do not change what a value is.
local unwrap = literal.unwrap

-- The local or global a name starts from: `M` in `M.handler`. nil for anything else.
local function rootOf(expr: syntax.CstExpr): any
	local cursor = unwrap(expr)
	while cursor.tag == "indexname" do
		cursor = unwrap((cursor :: syntax.CstExprIndexName).expression)
	end
	if cursor.tag == "local" then
		return (cursor :: syntax.CstExprLocal)["local"]
	elseif cursor.tag == "global" then
		return (cursor :: syntax.CstExprGlobal).name.text
	end
	return nil
end

-- A name and the fields read off it: `state.on` and `state["on"]` are `state` and `{ "on" }`. Any other `[k]` index
-- cuts the path there, so `state[k].on` is `state` and `{}`, which matches anything under `state`; `keys` holds the
-- `k`s, since a key the loop makes new (`seen[p]`) makes the whole path new each pass.
type Path = { root: any, fields: { string }, keys: { syntax.CstExpr } }

local function pathOf(expr: syntax.CstExpr): Path?
	local fields: { string } = {}
	local keys: { syntax.CstExpr } = {}
	local cursor = unwrap(expr)
	while cursor.tag == "indexname" or cursor.tag == "index" do
		if cursor.tag == "indexname" then
			table.insert(fields, 1, (cursor :: syntax.CstExprIndexName).index.text)
		else
			local key = unwrap((cursor :: syntax.CstExprIndexExpr).index)
			if key.tag == "string" then
				table.insert(fields, 1, (key :: syntax.CstExprConstantString).value.text)
			else
				table.clear(fields)
				table.insert(keys, key)
			end
		end
		cursor = unwrap((cursor :: any).expression)
	end
	if cursor.tag == "local" then
		return { root = (cursor :: syntax.CstExprLocal)["local"], fields = fields, keys = keys }
	elseif cursor.tag == "global" then
		return { root = (cursor :: syntax.CstExprGlobal).name.text, fields = fields, keys = keys }
	end
	return nil
end

-- True when writing one path can change the other: same root, and one path's fields begin the other's.
local function overlaps(a: Path, b: Path): boolean
	if a.root ~= b.root then
		return false
	end
	for i = 1, math.min(#a.fields, #b.fields) do
		if a.fields[i] ~= b.fields[i] then
			return false
		end
	end
	return true
end

-- The targets of `=` and compound assignments in `block`, not counting those in a function it defines.
local function localWrites(block: any): { syntax.CstExpr }
	local found: { syntax.CstExpr } = {}
	local scan = visit.skipFunctions(visitor.create())
	scan.visitStatAssign = function(node: syntax.CstStatAssign)
		for _, var in node.variables do
			table.insert(found, var)
		end
		return true
	end
	scan.visitStatCompoundAssign = function(node: syntax.CstStatCompoundAssign)
		table.insert(found, node.variable)
		return true
	end
	visitor.visit(block, scan)
	return found
end

local function isConstant(expr: syntax.CstExpr): boolean
	return CONSTANT_TAGS[unwrap(expr).tag] == true
end

-- A number, written with or without a minus sign (`1`, `-1`).
local function isNumeric(expr: syntax.CstExpr): boolean
	return datatypeCall.numberValue(expr) ~= nil
end

local function lint(
	root: syntax.CstStatBlock,
	sourcepath: path.Path?,
	context: lintTypes.RuleContext
): { lintTypes.LintViolation }
	api.use(context)
	local violations = {}
	local resolver = resolve.create(root)
	-- Where each reported connect sits in `violations`, so a warning from an inner loop can replace the `info` an outer loop
	-- gave the same call.
	local reported: { [syntax.CstExprCall]: number } = {}
	local reportedInfo: { [syntax.CstExprCall]: true } = {}

	-- A local or global assigned anywhere in the file can be swapped by a function the loop calls, so it is never
	-- trusted. Only the name itself counts: `t.x = 1` does not reassign `t`.
	local reassigned: Marks = {}
	local function markReassigned(target: syntax.CstExpr)
		if target.tag == "local" or target.tag == "global" then
			reassigned[rootOf(target)] = true
		end
	end
	local collector = visitor.create()
	collector.visitStatAssign = function(node: syntax.CstStatAssign)
		for _, var in node.variables do
			markReassigned(var)
		end
		return true
	end
	collector.visitStatCompoundAssign = function(node: syntax.CstStatCompoundAssign)
		markReassigned(node.variable)
		return true
	end
	collector.visitStatFunction = function(node: syntax.CstStatFunction)
		markReassigned(node.name)
		return true
	end
	local localFunctions: { [syntax.CstLocal]: syntax.CstStatLocalFunction } = {}
	collector.visitStatLocalFunction = function(node: syntax.CstStatLocalFunction)
		localFunctions[node.name] = node
		return true
	end
	visitor.visit(root, collector)

	-- The `local function` a call statement runs, when the name is never reassigned and the loop does not define it.
	local function calledFunction(expression: syntax.CstExpr, changing: Marks): syntax.CstStatLocalFunction?
		local call = unwrap(expression)
		if call.tag ~= "call" then
			return nil
		end
		local func = unwrap((call :: syntax.CstExprCall).func)
		if func.tag ~= "local" then
			return nil
		end
		local binding = (func :: syntax.CstExprLocal)["local"]
		if changing[binding] or reassigned[binding] then
			return nil
		end
		return localFunctions[binding]
	end

	-- The names a file writes to, apart from `x += 1`, which also reads `x`.
	local written = writes.targets(root)
	local compound = writes.compoundTargets(root)

	-- A local read outside the function that writes the connection can disconnect it whenever that read runs
	-- (`local function stop() conn:Disconnect() end`, or a read in the chunk while a worker yields). Reads are filed
	-- under the innermost function that holds them, and the chunk under the root, and each assignment under the
	-- function it is written in. A read in that same scope (before or after the loop) cannot disconnect an earlier
	-- pass's connection, so only a read in some other scope counts.
	local readIn: { [syntax.CstLocal]: { [any]: true } } = {}
	local writtenIn: { [syntax.CstStat]: any } = {}
	local function scanFunction(scope: any)
		local usage = visitor.create()
		usage.visitExprLocal = function(node: syntax.CstExprLocal)
			if not written[node] or compound[node] then
				local readers = readIn[node["local"]]
				if not readers then
					readers = {}
					readIn[node["local"]] = readers
				end
				readers[scope] = true
			end
			return true
		end
		usage.visitStatAssign = function(node: syntax.CstStatAssign)
			writtenIn[node] = scope
			return true
		end
		local function nested(node: any): boolean
			if node ~= scope then
				scanFunction(node)
				return false
			end
			return true
		end
		usage.visitExprFunction = nested
		usage.visitStatFunction = nested
		usage.visitStatLocalFunction = nested
		-- `typeof` is erased, so its operand is never read.
		usage.visitTypeTypeof = function()
			return false
		end
		visitor.visit(scope, usage)
	end
	scanFunction(root)
	local function readInOtherFunction(binding: syntax.CstLocal, statement: syntax.CstStat): boolean
		for scope in readIn[binding] or {} do
			if scope ~= writtenIn[statement] then
				return true
			end
		end
		return false
	end

	-- What a loop makes new on each pass: its own variables, anything declared in its body, and the name of any
	-- function it defines with a `function` statement.
	local function changingNames(body: syntax.CstStatBlock, variables: { syntax.CstLocal }): Marks
		local changing: Marks = {}
		for _, var in variables do
			changing[var] = true
		end

		local declarations = visitor.create()
		declarations.visitStatLocalDeclaration = function(node: syntax.CstStatLocal)
			for _, var in node.variables do
				changing[var] = true
			end
			return true
		end
		declarations.visitStatConstDeclaration = function(node: syntax.CstStatConst)
			for _, var in node.variables do
				changing[var] = true
			end
			return true
		end
		declarations.visitStatFor = function(node: syntax.CstStatFor)
			changing[node.variable] = true
			return true
		end
		declarations.visitStatForIn = function(node: syntax.CstStatForIn)
			for _, var in node.variables do
				changing[var] = true
			end
			return true
		end
		-- A function's own parameters and locals are not the loop's, so stop at every function.
		declarations.visitStatLocalFunction = function(node: syntax.CstStatLocalFunction)
			changing[node.name] = true
			return false
		end
		declarations.visitStatFunction = function(node: syntax.CstStatFunction)
			-- `function name()` and `function M.name()` make a new closure each pass.
			local defined = rootOf(node.name)
			if defined ~= nil then
				changing[defined] = true
			end
			return false
		end
		declarations.visitExprFunction = function()
			return false
		end
		visitor.visit(body :: any, declarations)

		return changing
	end

	-- True when `expr` is the same instance on every pass: a local or global nothing assigns, a service, or
	-- `game.<Service>`. A property read or a child lookup is not, since it can name a different instance each pass.
	local function isSameValue(expr: syntax.CstExpr, changing: Marks): boolean
		local inner = unwrap(expr)
		local tag = inner.tag
		if tag == "global" then
			local global = (inner :: syntax.CstExprGlobal).name.text
			return not reassigned[global] and not changing[global]
		elseif tag == "local" then
			local binding = (inner :: syntax.CstExprLocal)["local"]
			return not changing[binding] and not reassigned[binding]
		elseif tag == "indexname" then
			-- A service is always parented to the DataModel under its class name.
			local indexed = inner :: syntax.CstExprIndexName
			local base = unwrap(indexed.expression)
			if base.tag ~= "global" or (base :: syntax.CstExprGlobal).name.text ~= "game" or reassigned.game then
				return false
			end
			local cls = api.class(indexed.index.text)
			return cls ~= nil and (cls.service == true or not api.kindsKnown(indexed.index.text))
		elseif tag == "call" then
			local call = inner :: syntax.CstExprCall
			if call.func.tag ~= "indexname" then
				return false
			end
			local func = call.func :: syntax.CstExprIndexName
			if func.accessor.text ~= ":" or not SERVICE_METHODS[api.canonicalName(func.index.text)] then
				return false
			end
			if not isSameValue(func.expression, changing) then
				return false
			end
			for _, arg in call.arguments do
				if not isConstant(arg) then
					return false
				end
			end
			return true
		end
		return false
	end

	-- The signal a receiver stands for: a never-reassigned local declared outside the loop is its initializer, so
	-- `local touched = part.Touched` ... `touched:Connect(f)` is judged as `part.Touched:Connect(f)`. Anything else is
	-- returned as it is.
	local function signalOf(receiver: syntax.CstExpr, changing: Marks): syntax.CstExpr
		local current = unwrap(receiver)
		-- A chain of locals (`local b = a`) ends; a cycle cannot occur, since a local is declared before its value is used.
		while current.tag == "local" do
			local binding = (current :: syntax.CstExprLocal)["local"]
			if changing[binding] or reassigned[binding] then
				break
			end
			local init = resolver.initializerOf(current)
			if not init then
				break
			end
			current = unwrap(init)
		end
		return current
	end

	-- True when a `:Connect` receiver is the same signal on every pass: an event read straight off a same value, or a
	-- property / attribute signal asked of one.
	local function isSameSignal(receiver: syntax.CstExpr, changing: Marks): boolean
		local inner = unwrap(receiver)
		if inner.tag == "indexname" then
			return isSameValue((inner :: syntax.CstExprIndexName).expression, changing)
		elseif inner.tag == "call" then
			local call = inner :: syntax.CstExprCall
			if call.func.tag ~= "indexname" then
				return false
			end
			local func = call.func :: syntax.CstExprIndexName
			if func.accessor.text ~= ":" or not SIGNAL_METHODS[api.canonicalName(func.index.text)] then
				return false
			end
			if not isSameValue(func.expression, changing) then
				return false
			end
			for _, arg in call.arguments do
				if not isConstant(arg) and not isSameValue(arg, changing) then
					return false
				end
			end
			return true
		end
		return false
	end

	-- The event a `:Connect` receiver names, as text for the message, and a docs link.
	local function describeEvent(receiver: syntax.CstExpr): (string?, string?)
		local inner = unwrap(receiver)
		if inner.tag == "indexname" then
			local indexed = inner :: syntax.CstExprIndexName
			local base = resolver.classOf(indexed.expression)
			if not base then
				return nil, nil
			end
			local member, owner, canonical = api.findMember(base.className, indexed.index.text)
			if member and owner and member.kind == api.MemberKind.Event then
				local shown = canonical or indexed.index.text
				return `{owner}.{shown}`, api.classUrl(owner, shown)
			end
		elseif inner.tag == "call" then
			local call = inner :: syntax.CstExprCall
			if call.func.tag == "indexname" then
				local func = call.func :: syntax.CstExprIndexName
				local method = api.canonicalName(func.index.text)
				local base = resolver.classOf(func.expression)
				if
					func.accessor.text == ":"
					and SIGNAL_METHODS[method]
					and base
					and api.isA(base.className, "Instance")
				then
					local argument = resolver.stringArg(call, 1)
					local shown = if argument then `{method}("{argument}")` else `{method}()`
					return shown, api.classUrl("Instance", method)
				end
			end
		end
		return nil, nil
	end

	-- A different handler on each pass: one that uses a value the loop makes new, one the loop defines, or one kept
	-- in a local the loop reassigns.
	local function usesChanging(args: { syntax.CstExpr }, changing: Marks): boolean
		local found = false
		local scan = visitor.create()
		scan.visitExprLocal = function(node: syntax.CstExprLocal)
			if changing[node["local"]] then
				found = true
			end
			return not found
		end
		scan.visitExprGlobal = function(node: syntax.CstExprGlobal)
			if changing[node.name.text] then
				found = true
			end
			return not found
		end
		scan.visitExprVarargs = function()
			if changing[VARARGS] then
				found = true
			end
			return false
		end
		for _, arg in args do
			local direct = unwrap(arg)
			if direct.tag == "local" and reassigned[(direct :: syntax.CstExprLocal)["local"]] then
				return true
			end
			visitor.visit(arg :: any, scan)
			if found then
				return true
			end
		end
		return false
	end

	-- True when an `if` condition can differ from one pass to the next: it calls something, reads a property, or uses
	-- a variable that changes or is assigned. A condition made only of constants and same values is the same each pass.
	local function conditionVaries(condition: syntax.CstExpr, changing: Marks): boolean
		local varies = false
		local scan = visitor.create()
		local function mark()
			varies = true
			return false
		end
		scan.visitExprCall = mark
		scan.visitExprIndexName = mark
		scan.visitExprIndexExpr = mark
		scan.visitExprLocal = function(node: syntax.CstExprLocal)
			local binding = node["local"]
			if changing[binding] or reassigned[binding] then
				varies = true
			end
			return not varies
		end
		scan.visitExprGlobal = function(node: syntax.CstExprGlobal)
			local global = node.name.text
			if not ENGINE_GLOBALS[global] or reassigned[global] or changing[global] then
				varies = true
			end
			return not varies
		end
		scan.visitExprVarargs = function()
			varies = varies or changing[VARARGS] == true
			return false
		end
		visitor.visit(condition :: any, scan)
		return varies
	end

	-- Returns a test for blocks of this `if` that set what its own conditions read: `if not on then on = true ... end`.
	-- A block that does so is a one-shot guard, whatever else the condition reads. A branch that does not set it is not
	-- one-shot: it can run on every pass after the guard is set.
	--
	-- A write matches a read when one path is a prefix of the other (`state = {}` sets `state.on`, `conns.x = c` changes
	-- `next(conns)`); `item.used` does not set `item.ready`. A value the loop makes new (`item` in `for _, item in items`)
	-- is a fresh guard each pass, so it guards nothing, and a write in a function the block defines may never run.
	local function guardSetter(node: syntax.CstStatIf, changing: Marks): (block: any) -> boolean
		-- A path the loop makes new: its root, or a key it is indexed by (`seen[p]` for a loop's `p`).
		local function isNew(found: Path): boolean
			if changing[found.root] then
				return true
			end
			for _, key in found.keys do
				if usesChanging({ key }, changing) then
					return true
				end
			end
			return false
		end
		local read: { Path } = {}
		local function record(expr: syntax.CstExpr): boolean
			local found = pathOf(expr)
			if not found then
				return false
			end
			if not isNew(found) then
				table.insert(read, found)
			end
			return true
		end
		local scan = visitor.create()
		scan.visitExprLocal = function(local_: syntax.CstExprLocal)
			record(local_)
			return true
		end
		scan.visitExprGlobal = function(global: syntax.CstExprGlobal)
			record(global)
			return true
		end
		-- The whole chain is one read; its links are not reads of their own. A `[k]` key is still read on its own.
		scan.visitExprIndexName = function(indexed: syntax.CstExprIndexName)
			return not record(indexed)
		end
		scan.visitExprIndexExpr = function(indexed: syntax.CstExprIndexExpr)
			if record(indexed) then
				visitor.visit(indexed.index :: any, scan)
				return false
			end
			return true
		end
		visitor.visit(node.condition :: any, scan)
		for _, branch in node.elseifs do
			visitor.visit(branch.condition :: any, scan)
		end
		return function(block: any): boolean
			if not block then
				return false
			end
			for _, target in localWrites(block) do
				local wrote = pathOf(target)
				if wrote and not isNew(wrote) then
					for _, candidate in read do
						if overlaps(wrote, candidate) then
							return true
						end
					end
				end
			end
			return false
		end
	end

	-- True when the loop (its body and its `while` / `until` condition, closures included) reads `binding`.
	local function readInLoop(body: syntax.CstStatBlock, condition: syntax.CstExpr?, binding: syntax.CstLocal): boolean
		local found = false
		local scan = visitor.create()
		scan.visitExprLocal = function(node: syntax.CstExprLocal)
			if node["local"] == binding and (not written[node] or compound[node]) then
				found = true
			end
			return not found
		end
		-- `typeof` is erased, so its operand is never read.
		scan.visitTypeTypeof = function()
			return false
		end
		visitor.visit(body :: any, scan)
		if condition and not found then
			visitor.visit(condition :: any, scan)
		end
		return found
	end

	-- Checks `body` as the body of a loop. With `caller`, `body` is a function the loop calls once per pass (one call
	-- deep, never further): its parameters and locals are new on each call, a `return` ends only the call, and a
	-- connection it assigns may be read by the caller, so only a dropped connect is reported.
	local function checkLoop(
		body: syntax.CstStatBlock,
		variables: { syntax.CstLocal },
		condition: syntax.CstExpr?,
		numericFor: boolean?,
		caller: Caller?
	)
		local changing = changingNames(body, variables)
		if caller then
			for mark in caller.changing do
				changing[mark] = true
			end
			changing[VARARGS] = true
		end

		-- Connects that run once however often the loop would, so they are not reported: followed by a `break` or
		-- `return` in their own block, in a branch that sets the flag its `if` reads (`if not on then on = true ...`), or
		-- in the branch of `if i == 1` for a numeric `for` counter. Other connects under a changing condition are in
		-- `unjudged`.
		local exits: { [syntax.CstStat]: true } = {}

		-- `i == 1`: the counter of a numeric `for` against a number is true on one pass at most. Any other iterator can
		-- yield the same value again (`for word in text:gmatch(...)`), and a counter the body reassigns can match on
		-- every pass.
		local function isFirstPassTest(condition: syntax.CstExpr): boolean
			local test = unwrap(condition)
			if not numericFor or variables[1] == nil or reassigned[variables[1]] or test.tag ~= "binary" then
				return false
			end
			local binary = test :: syntax.CstExprBinary
			if binary.operator.text ~= "==" then
				return false
			end
			local function isCounter(expr: syntax.CstExpr): boolean
				local inner = unwrap(expr)
				return inner.tag == "local" and (inner :: syntax.CstExprLocal)["local"] == variables[1]
			end
			return (isCounter(binary.lhsOperand) and isNumeric(binary.rhsOperand))
				or (isCounter(binary.rhsOperand) and isNumeric(binary.lhsOperand))
		end

		-- Connects under a condition that can change but sets nothing the block could be guarding on: they may repeat or
		-- may not, so they are reported at `info`.
		local unjudged: { [syntax.CstStat]: true } = {}

		-- The blocks of loops nested in this one. A `break` in them leaves that loop, not this one.
		local nested: { [syntax.CstStatBlock]: true } = {}
		local function markNested(loopBody: syntax.CstStatBlock)
			local marker = visitor.create()
			marker.visitStatBlock = function(block: syntax.CstStatBlock)
				nested[block] = true
				return true
			end
			visitor.visit(loopBody :: any, marker)
		end
		-- The numeric `for` loops nested in this one, by counter.
		local nestedCounters: { [syntax.CstLocal]: syntax.CstStatFor } = {}
		local finder = visitor.create()
		finder.visitStatFor = function(node: syntax.CstStatFor)
			markNested(node.body)
			nestedCounters[node.variable] = node
			return true
		end
		finder.visitStatForIn = function(node: syntax.CstStatForIn)
			markNested(node.body)
			return true
		end
		finder.visitStatWhile = function(node: syntax.CstStatWhile)
			markNested(node.body)
			return true
		end
		finder.visitStatRepeat = function(node: syntax.CstStatRepeat)
			markNested(node.body)
			return true
		end
		visitor.visit(body :: any, finder)

		-- Adds every call and assignment statement inside `node` to `marked` (default `exits`, the connects that run once
		-- per entry to the loop; `unjudged` for those under a condition the rule cannot call).
		local function markOnce(node: any, marked: { [syntax.CstStat]: true }?)
			if not node then
				return
			end
			local set = marked or exits
			local marker = visitor.create()
			marker.visitStatExpr = function(statement: syntax.CstStatExpr)
				set[statement] = true
				return true
			end
			marker.visitStatAssign = function(statement: syntax.CstStatAssign)
				set[statement] = true
				return true
			end
			visitor.visit(node, marker)
		end

		local v = visit.skipFunctions(visitor.create())
		v.visitStatBlock = function(block: syntax.CstStatBlock)
			local statements: { syntax.CstStat } = {}
			for _, statement in block.statements do
				table.insert(statements, statement)
			end
			local exitAt = 0
			for i = #statements, 1, -1 do
				local tag = statements[i].tag
				if (tag == "return" and not caller) or (tag == "break" and not nested[block]) then
					exitAt = i
					break
				end
			end
			-- Everything before the exit runs once per entry, including inside a loop nested before it: that loop's
			-- own pass reports it if it repeats.
			for i = 1, exitAt - 1 do
				markOnce(statements[i])
			end
			-- `if done then return end done = true ...`: what follows an `if` whose only branch exits runs only when its
			-- condition is false, so it is that `if`'s `else`, and is judged the same way. Which loop or call the exit leaves
			-- does not matter; it skips the rest of the block either way.
			for i, statement in statements do
				if statement.tag == "conditional" then
					local node = statement :: syntax.CstStatIf
					local last: syntax.CstStat? = nil
					for _, inner in node.thenBlock.statements do
						last = inner
					end
					local endsInExit = last ~= nil
						and (last.tag == "return" or last.tag == "break" or last.tag == "continue")
					if
						endsInExit
						and #node.elseifs == 0
						and not node.elseBlock
						and conditionVaries(node.condition, changing)
					then
						local sets = guardSetter(node, changing)
						local guarded = false
						for j = i + 1, #statements do
							guarded = guarded or sets(statements[j])
						end
						for j = i + 1, #statements do
							markOnce(statements[j], if guarded then exits else unjudged)
						end
					end
				end
			end
			return true
		end
		-- `i == 1` on the counter of a `for i = 1, n` nested in this loop: its block runs on the first pass of each entry to
		-- that loop, so once per pass of this one. Only the start value is certain to come up.
		local function isNestedFirstPass(test: syntax.CstExpr): boolean
			local binary = unwrap(test)
			if binary.tag ~= "binary" or (binary :: syntax.CstExprBinary).operator.text ~= "==" then
				return false
			end
			local function matches(counter: syntax.CstExpr, value: syntax.CstExpr): boolean
				local inner = unwrap(counter)
				if inner.tag ~= "local" then
					return false
				end
				local binding = (inner :: syntax.CstExprLocal)["local"]
				local loop = nestedCounters[binding]
				if not loop or loop.step or reassigned[binding] then
					return false
				end
				local start = datatypeCall.numberValue(loop.from)
				local stop = datatypeCall.numberValue(loop.to)
				return start ~= nil and start == datatypeCall.numberValue(value) and (stop == nil or stop >= start)
			end
			local b = binary :: syntax.CstExprBinary
			return matches(b.lhsOperand, b.rhsOperand) or matches(b.rhsOperand, b.lhsOperand)
		end

		v.visitStatIf = function(node: syntax.CstStatIf)
			local varies = conditionVaries(node.condition, changing)
			for _, branch in node.elseifs do
				varies = varies or conditionVaries(branch.condition, changing)
			end
			if varies then
				-- A branch that sets a flag its condition reads is one-shot; any other is only unknown.
				local sets = guardSetter(node, changing)
				-- `if i == 1 then` runs its block on one pass, but the branches after it run on all the others.
				local first = isFirstPassTest(node.condition)
				if first or sets(node.thenBlock) then
					markOnce(node.thenBlock, exits)
				elseif not isNestedFirstPass(node.condition) then
					markOnce(node.thenBlock, unjudged)
				end
				for _, branch in node.elseifs do
					markOnce(branch.thenBlock, if sets(branch.thenBlock) then exits else unjudged)
				end
				markOnce(node.elseBlock, if sets(node.elseBlock) then exits else unjudged)
			end
			return true
		end
		local function isConnectCall(expression: syntax.CstExpr): boolean
			local call = unwrap(expression)
			if call.tag ~= "call" or (call :: syntax.CstExprCall).func.tag ~= "indexname" then
				return false
			end
			local func = (call :: syntax.CstExprCall).func :: syntax.CstExprIndexName
			return func.accessor.text == ":" and CONNECT_METHODS[api.canonicalName(func.index.text)] == true
		end
		-- Reports `expression` when it is a connect that repeats. `kept` is the local an assignment stores the connection in.
		local function checkConnect(statement: syntax.CstStat, expression: syntax.CstExpr, kept: syntax.CstLocal?)
			local call = unwrap(expression)
			if call.tag ~= "call" or exits[statement] then
				return
			end
			local connect = call :: syntax.CstExprCall
			if connect.func.tag ~= "indexname" then
				return
			end
			local func = connect.func :: syntax.CstExprIndexName
			local method = api.canonicalName(func.index.text)
			if func.accessor.text ~= ":" or not CONNECT_METHODS[method] then
				return
			end
			local signal = signalOf(func.expression, changing)
			if not isSameSignal(signal, changing) then
				return
			end
			local event, url = describeEvent(signal)
			if not event then
				return
			end
			if usesChanging(calls.args(connect), changing) then
				return
			end

			local severity = if unjudged[statement] or (caller and caller.unjudged) then "info" else "warning"
			if reported[connect] and (severity == "info" or not reportedInfo[connect]) then
				return
			end
			local loop = if caller then `a loop that calls \`{caller.name}()\`` else "this loop"
			local when = if severity == "info"
				then `may run on every pass of {loop} (it is under a condition that could not be judged to run once)`
				else `runs on every pass of {loop}`
			-- The implicit `self` of `function C:method()` is a local with no name token.
			local keptName = if kept then (if kept.name then kept.name.text else "self") else nil
			local effect = if keptName
				then `stores the connection in \`{keptName}\`, which loses the one from the pass before, so a handler is added each time and only the last can be disconnected. Disconnect \`{keptName}\` before connecting again, or connect once before the loop.`
				else "drops the connection, so a handler is added each time and none can be disconnected. Connect once before the loop, or keep the connection and Disconnect it."
			local found =
				violation(name, sourcepath, func.indexLocation, `{event}:{method}() {when} and {effect}`, severity, url)
			local at = reported[connect]
			if at then
				violations[at] = found
				reportedInfo[connect] = nil
			else
				table.insert(violations, found)
				reported[connect] = #violations
			end
			if severity == "info" then
				reportedInfo[connect] = true
			end
		end
		v.visitStatExpr = function(node: syntax.CstStatExpr)
			checkConnect(node, node.expression, nil)
			if not caller and not exits[node] then
				local called = calledFunction(node.expression, changing)
				if called then
					local parameters: { syntax.CstLocal } = {}
					for _, parameter in called.func.parameters do
						table.insert(parameters, parameter)
					end
					checkLoop(called.func.body, parameters, nil, false, {
						name = called.name.name.text,
						changing = changing,
						unjudged = unjudged[node] == true,
					})
				end
			end
			return true
		end
		-- `conn = ev:Connect(f)`: a plain local the loop does not declare, which nothing reads, so nothing between one
		-- pass and the next can disconnect the connection it holds. Any read (`if conn then conn:Disconnect() end`,
		-- `cleanup(conn)`), any read outside the writing function, a global, a table field or a multiple assignment
		-- is left alone.
		v.visitStatAssign = function(node: syntax.CstStatAssign)
			if caller then
				return true
			end
			local target, value
			for _, var in node.variables do
				if target then
					return true
				end
				target = var
			end
			for _, expr in node.values do
				if value then
					return true
				end
				value = expr
			end
			if target and value and target.tag == "local" and not exits[node] and isConnectCall(value) then
				-- The scans below walk the whole loop, so they wait until the value is known to be a connect.
				local binding = (target :: syntax.CstExprLocal)["local"]
				if
					not changing[binding]
					and not readInOtherFunction(binding, node)
					and not readInLoop(body, condition, binding)
				then
					checkConnect(node, value, binding)
				end
			end
			return true
		end
		visitor.visit(body :: any, v)
	end

	local v = visitor.create()
	v.visitStatFor = function(node: syntax.CstStatFor)
		-- A literal range of at most one pass (`for i = 1, 1`) does not repeat.
		local from, to = node.from, node.to
		local once = not node.step
			and from.tag == "number"
			and to.tag == "number"
			and (to :: syntax.CstExprConstantNumber).value - (from :: syntax.CstExprConstantNumber).value < 1
		if not once then
			checkLoop(node.body, { node.variable }, nil, true)
		end
		return true
	end
	v.visitStatForIn = function(node: syntax.CstStatForIn)
		local variables: { syntax.CstLocal } = {}
		for _, var in node.variables do
			table.insert(variables, var)
		end
		checkLoop(node.body, variables)
		return true
	end
	v.visitStatWhile = function(node: syntax.CstStatWhile)
		local never = node.condition.tag == "boolean" and (node.condition :: syntax.CstExprConstantBool).value == false
		if not never then
			checkLoop(node.body, {}, node.condition)
		end
		return true
	end
	v.visitStatRepeat = function(node: syntax.CstStatRepeat)
		-- `repeat ... until true` is a block that runs once.
		local once = node.condition.tag == "boolean" and (node.condition :: syntax.CstExprConstantBool).value == true
		if not once then
			checkLoop(node.body, {}, node.condition)
		end
		return true
	end
	visitor.visit(root, v)

	return violations
end

return table.freeze({ name = name, lint = lint })

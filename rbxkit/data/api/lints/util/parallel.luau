-- Finds the statements that run in a parallel phase, where a member whose ThreadSafety does not allow it throws.
--
-- The phase is found by reading the code, not by running it: the callback body of a `ConnectParallel` /
-- `BindToMessageParallel` connection, and the statements after `task.desynchronize()` up to a `task.synchronize()`
-- in the same block. A statement that itself contains a synchronize or desynchronize call is left out, because the
-- phase changes inside it. A nested function is not special-cased here: a caller that must not look inside one (it
-- runs later, in an unknown phase) skips functions when it walks the statement.

local syntax = require("@std/syntax")
local visitor = require("@std/syntax/visitor")

local PARALLEL_CONNECTORS: { [string]: true } = { ConnectParallel = true, BindToMessageParallel = true }

-- `task.desynchronize()` -> "desynchronize"; any other call -> nil.
local function phaseCall(call: syntax.CstExprCall): string?
	if call.func.tag ~= "indexname" then
		return nil
	end
	local func = call.func :: syntax.CstExprIndexName
	if func.expression.tag ~= "global" or (func.expression :: syntax.CstExprGlobal).name.text ~= "task" then
		return nil
	end
	local method = func.index.text
	return if method == "desynchronize" or method == "synchronize" then method else nil
end

-- Whether a statement changes the phase somewhere inside it (below its own top-level call).
local function changesPhaseInside(statement: syntax.CstStat): boolean
	local found = false
	local v = visitor.create()
	v.visitExprCall = function(call: syntax.CstExprCall)
		if phaseCall(call) then
			found = true
		end
		return true
	end
	visitor.visit(statement :: any, v)
	return found
end

-- The statements of `root` that run in a parallel phase, in source order.
local function statements(root: syntax.CstStatBlock): { syntax.CstStat }
	local parallelBodies: { [syntax.CstStatBlock]: true } = {}
	local collector = visitor.create()
	collector.visitExprCall = function(call: syntax.CstExprCall)
		if call.func.tag == "indexname" and PARALLEL_CONNECTORS[(call.func :: syntax.CstExprIndexName).index.text] then
			for _, arg in call.arguments do
				if arg.tag == "function" then
					parallelBodies[(arg :: syntax.CstExprFunction).body] = true
				end
			end
		end
		return true
	end
	visitor.visit(root, collector)

	local found: { syntax.CstStat } = {}
	local blocks = visitor.create()
	blocks.visitStatBlock = function(block: syntax.CstStatBlock)
		local inParallel = parallelBodies[block] == true
		for _, statement in block.statements do
			local phase: string? = nil
			if statement.tag == "expression" then
				local expr = (statement :: syntax.CstStatExpr).expression
				if expr.tag == "call" then
					phase = phaseCall(expr :: syntax.CstExprCall)
				end
			end
			if phase then
				inParallel = phase == "desynchronize"
			elseif inParallel then
				if changesPhaseInside(statement) then
					inParallel = false
				else
					table.insert(found, statement)
				end
			end
		end
		return true
	end
	visitor.visit(root, blocks)

	return found
end

return table.freeze({ statements = statements })

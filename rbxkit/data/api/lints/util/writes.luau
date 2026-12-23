-- What a file writes to. Several rules treat a member differently when it is assigned (`part.Anchored = true`) than when
-- it is read, and each used to collect the assignment targets itself. Doing it here keeps them agreeing about what
-- counts as a write: `=`, the compound operators (`+=`, `..=`), and optionally the name in a function statement.

local syntax = require("@std/syntax")
local visitor = require("@std/syntax/visitor")

export type Pair = { target: syntax.CstExpr, value: syntax.CstExpr? }

-- The expressions `root` writes to: every variable of an `=` statement and of a compound assignment (`a.b += 1`).
-- With `functionNames`, also every `.` link of a name in a function statement (`function a.b.c()` writes `a.b.c` and
-- names `a.b`), for a rule whose fix would not parse there.
local function targets(root: syntax.CstStatBlock, functionNames: boolean?): { [syntax.CstExpr]: true }
	local written: { [syntax.CstExpr]: true } = {}
	local v = visitor.create()
	v.visitStatAssign = function(node: syntax.CstStatAssign)
		for _, var in node.variables do
			written[var] = true
		end
		return true
	end
	v.visitStatCompoundAssign = function(node: syntax.CstStatCompoundAssign)
		written[node.variable] = true
		return true
	end
	if functionNames then
		v.visitStatFunction = function(node: syntax.CstStatFunction)
			local cursor: syntax.CstExpr = node.name
			while true do
				written[cursor] = true
				if cursor.tag ~= "indexname" then
					break
				end
				cursor = (cursor :: syntax.CstExprIndexName).expression
			end
			return true
		end
	end
	visitor.visit(root, v)
	return written
end

-- The subset of `targets` that is also read: the variable of a compound assignment (`a.b += 1` reads `a.b`, then writes it).
local function compoundTargets(root: syntax.CstStatBlock): { [syntax.CstExpr]: true }
	local found: { [syntax.CstExpr]: true } = {}
	local v = visitor.create()
	v.visitStatCompoundAssign = function(node: syntax.CstStatCompoundAssign)
		found[node.variable] = true
		return true
	end
	visitor.visit(root, v)
	return found
end

-- The targets of an assignment statement paired with the value each receives, in order: `a, b = 1, 2` is
-- `(a, 1), (b, 2)`. A target with no value in the list (`a, b = 1`, or a call that fills the rest) has `value = nil`.
local function assignments(node: syntax.CstStatAssign): { Pair }
	local values: { syntax.CstExpr } = {}
	for _, value in node.values do
		table.insert(values, value)
	end
	local found: { Pair } = {}
	local i = 0
	for _, var in node.variables do
		i += 1
		table.insert(found, { target = var, value = values[i] })
	end
	return found
end

return table.freeze({ targets = targets, compoundTargets = compoundTargets, assignments = assignments })

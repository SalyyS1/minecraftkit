-- What a literal expression is, for rules that check a value against a declared type. Parentheses and `:: T`
-- do not change a value. Anything that is not a plain literal (a call, a name, `-1`) is unknown, and a rule
-- must not report it.

local syntax = require("@std/syntax")

export type Kind = "string" | "number" | "boolean" | "nil" | "table"
export type Literal = { kind: Kind, text: string? }

local function unwrap(expr: syntax.CstExpr): syntax.CstExpr
	local cursor = expr
	while cursor.tag == "group" or cursor.tag == "cast" do
		cursor = if cursor.tag == "group"
			then (cursor :: syntax.CstExprGroup).expression
			else (cursor :: syntax.CstExprTypeAssertion).operand
	end
	return cursor
end

local function of(expr: syntax.CstExpr): Literal?
	local inner = unwrap(expr)
	local tag = inner.tag
	if tag == "string" then
		return { kind = "string", text = (inner :: syntax.CstExprConstantString).value.text }
	elseif tag == "number" or tag == "boolean" or tag == "table" then
		return { kind = tag :: Kind }
	elseif tag == "nil" then
		return { kind = "nil" }
	end
	return nil
end

-- The name of the global an expression is, through parentheses and casts (`(math :: any)` is `math`), or nil. A
-- local with the same name is a different table, so it has no global name.
local function globalName(expr: syntax.CstExpr): string?
	local inner = unwrap(expr)
	if inner.tag ~= "global" then
		return nil
	end
	return (inner :: syntax.CstExprGlobal).name.text
end

-- The span of the characters between the quotes of a string literal, for a fix that replaces the text itself. The value
-- token's location starts on the opening quote and runs for `#value` columns, so it is not the name. The literal's own
-- span is wider by one quote on each side, or `2 + blockDepth` brackets on each side for a block string.
local function contentSpan(arg: syntax.CstExprConstantString): syntax.Span
	local pad = if arg.quoteStyle == "block" then 2 + arg.blockDepth else 1
	return syntax.span.create({
		beginLine = arg.location.beginLine,
		beginColumn = arg.location.beginColumn + pad,
		endLine = arg.location.endLine,
		endColumn = arg.location.endColumn - pad,
	})
end

return table.freeze({ of = of, unwrap = unwrap, globalName = globalName, contentSpan = contentSpan })

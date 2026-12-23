-- Reading a call to a datatype's constructor from syntax: `UDim2.new(1, 0, 1, 0)`, `Color3.new(255, 0, 0)`.
-- Rules that check the arguments of such a call share this, so each one only says what is wrong with them.

local literal = require("@util/literal")
local printer = require("@std/syntax/printer")
local syntax = require("@std/syntax")
local visitor = require("@std/syntax/visitor")

-- The datatype, the static's name and the arguments of `Datatype.method(...)` when `call` is exactly that (a global
-- `Datatype`, a `.` call), else nil. A local named like a datatype is a different value and does not match.
local function staticName(call: syntax.CstExprCall): (string?, string?, { syntax.CstExpr }?)
	if call.func.tag ~= "indexname" then
		return nil, nil, nil
	end
	local func = call.func :: syntax.CstExprIndexName
	if func.accessor.text ~= "." or func.expression.tag ~= "global" then
		return nil, nil, nil
	end
	local args: { syntax.CstExpr } = {}
	for _, arg in call.arguments do
		table.insert(args, arg)
	end
	return (func.expression :: syntax.CstExprGlobal).name.text, func.index.text, args
end

-- The arguments of `Datatype.method(...)` when `call` is exactly that (the global `Datatype`, a `.` call), else nil.
local function staticCall(call: syntax.CstExprCall, datatype: string, method: string): { syntax.CstExpr }?
	local foundDatatype, foundMethod, args = staticName(call)
	if foundDatatype ~= datatype or foundMethod ~= method then
		return nil
	end
	return args
end

-- True when the last argument can stand for several values (`...`, `unpack(t)`, `table.unpack(t)`), so the number of
-- arguments the call really passes is not known.
local function mayExpand(args: { syntax.CstExpr }): boolean
	local last = args[#args]
	if not last then
		return false
	end
	local inner = literal.unwrap(last)
	if inner.tag == "vararg" then
		return true
	elseif inner.tag == "call" then
		local func = (inner :: syntax.CstExprCall).func
		if func.tag == "global" then
			return (func :: syntax.CstExprGlobal).name.text == "unpack"
		elseif func.tag == "indexname" then
			local indexed = func :: syntax.CstExprIndexName
			return indexed.index.text == "unpack"
				and indexed.expression.tag == "global"
				and (indexed.expression :: syntax.CstExprGlobal).name.text == "table"
		end
	end
	return false
end

-- The value of a number literal, `-` included (`-1`), or nil for anything that is not one.
local function numberValue(expr: syntax.CstExpr): number?
	local inner = literal.unwrap(expr)
	if inner.tag == "number" then
		return (inner :: syntax.CstExprConstantNumber).value
	elseif inner.tag == "unary" then
		local unary = inner :: syntax.CstExprUnary
		if unary.operator.text == "-" then
			local operand = literal.unwrap(unary.operand)
			if operand.tag == "number" then
				return -(operand :: syntax.CstExprConstantNumber).value
			end
		end
	end
	return nil
end

-- An argument as source text, for rebuilding a call in a fix. nil when it cannot be copied safely: a comment in it
-- would be copied into, or cut off by, the line it lands on. A line break is fine: the text goes back between the
-- parentheses of a call, where it stays one expression (an `if` expression written over three lines, say), and it keeps
-- its own indentation.
local function sourceText(expr: syntax.CstExpr): string?
	local text = printer.printNode(expr):gsub("^%s+", ""):gsub("%s+$", "")
	if text:find("--", 1, true) then
		return nil
	end
	return text
end

local function triviaText(trivia: { syntax.Trivia }): string
	local parts = {}
	for _, item in trivia do
		table.insert(parts, item.text)
	end
	return table.concat(parts)
end

-- `printer.printNode` begins with the leading trivia of the node's first token. That trivia is before the node.
local function leadingTriviaText(node: syntax.CstNode): string
	local text: string? = nil
	local walker = visitor.create(function(current: syntax.CstNode): boolean
		if text == nil and current.kind == "token" then
			text = triviaText(current.leadingTrivia)
		end
		-- The first token is enough; its leading trivia is the prefix `printNode` emits.
		return text == nil
	end)
	visitor.visit(node, walker)
	return text or ""
end

-- True when a comment sits anywhere from the start of `node` to `last`, its final token. A fix that rewrites the whole
-- node would delete it. A comment before the node, or after `last`, is outside `node.location` and does not count.
local function hasCommentIn(node: syntax.CstNode, last: syntax.CstToken<string>?): boolean
	local text = printer.printNode(node)
	local leading = leadingTriviaText(node)
	if leading ~= "" and text:sub(1, #leading) == leading then
		text = text:sub(#leading + 1)
	end
	if last then
		local suffix = triviaText(last.trailingTrivia)
		if suffix ~= "" and text:sub(-#suffix) == suffix then
			text = text:sub(1, -#suffix - 1)
		end
	end
	return text:find("--", 1, true) ~= nil
end

-- `hasCommentIn` for a call, up to its closing parenthesis.
local function hasComment(call: syntax.CstExprCall): boolean
	return hasCommentIn(call, call.closeParens)
end

return table.freeze({
	staticName = staticName,
	staticCall = staticCall,
	mayExpand = mayExpand,
	numberValue = numberValue,
	sourceText = sourceText,
	hasComment = hasComment,
	hasCommentIn = hasCommentIn,
})

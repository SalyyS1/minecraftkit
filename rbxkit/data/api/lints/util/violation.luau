local lintTypes = require("@std/commands/lint/types")
local path = require("@std/path")
local syntax = require("@std/syntax")

export type Violation = lintTypes.LintViolation

local function violation(
	lintname: string,
	sourcepath: path.Path?,
	location: syntax.Span,
	message: string,
	severity: lintTypes.severity,
	target: string?,
	fix: { location: syntax.Span, fix: string }?
): Violation
	local v: Violation = {
		lintname = lintname,
		location = location,
		message = message,
		severity = severity,
		sourcepath = sourcepath,
		target = target,
		suggestedfix = fix,
	}
	return v
end

return violation

--!strict
-- @part format | numbers and times as players read them: 1.23M, 1,234, 2:05, 1d 4h | needs
--
--	Format.short(1234567)     -- "1.23M"      never more than the player has: 999,999 is "999K", not "1M"
--	Format.commas(1234567)    -- "1,234,567"
--	Format.clock(125)         -- "2:05"       3725 is "1:02:05"
--	Format.span(97200)        -- "1d 3h"      the two largest parts
--	Format.place(22)          -- "22nd"
--	Format.parse("1.5M")      -- 1500000      nil when it is no number; for commands of the owner
local Format = {}

local ENDS = { "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc" }

function Format.short(value: number): string
	if value ~= value then
		return "?"
	elseif value < 0 then
		return "-" .. Format.short(-value)
	elseif value < 1000 then
		return string.format("%d", math.floor(value))
	end
	local group = math.floor(math.log10(value) / 3)
	if value >= 1000 ^ (group + 1) then -- the logarithm of 1000 may be a hair too small
		group += 1
	end
	if group > #ENDS then
		return string.format("%.2e", value)
	end
	local part = value / 1000 ^ group
	local digits = if part < 10 then 2 elseif part < 100 then 1 else 0
	part = math.floor(part * 10 ^ digits + 1e-9) / 10 ^ digits
	local text = string.format(`%.{digits}f`, part)
	if digits > 0 then
		text = string.gsub(string.gsub(text, "0+$", ""), "%.$", "") :: any
	end
	return text .. ENDS[group]
end

function Format.commas(value: number): string
	local sign = if value < 0 then "-" else ""
	local text = string.format("%.0f", math.floor(math.abs(value)))
	local first = #text % 3
	local parts = {}
	if first > 0 then
		table.insert(parts, string.sub(text, 1, first))
	end
	for at = first + 1, #text, 3 do
		table.insert(parts, string.sub(text, at, at + 2))
	end
	return sign .. table.concat(parts, ",")
end

-- A countdown. Rounds up, so "0:00" means that it is really over.
function Format.clock(seconds: number): string
	local all = math.max(0, math.ceil(seconds - 1e-6))
	local hours, minutes, rest = all // 3600, all // 60 % 60, all % 60
	return if hours > 0 then string.format("%d:%02d:%02d", hours, minutes, rest) else string.format("%d:%02d", minutes, rest)
end

function Format.span(seconds: number): string
	local all = math.max(0, math.floor(seconds))
	local parts = {}
	for _, unit in { { 86400, "d" }, { 3600, "h" }, { 60, "m" }, { 1, "s" } } :: { any } do
		local count = all // unit[1]
		if count > 0 and #parts < 2 then
			table.insert(parts, `{count}{unit[2]}`)
		elseif #parts > 0 then
			break
		end
		all %= unit[1]
	end
	return if #parts == 0 then "0s" else table.concat(parts, " ")
end

function Format.place(rank: number): string
	local last, two = rank % 10, rank % 100
	local tail = if two >= 11 and two <= 13 then "th" elseif last == 1 then "st" elseif last == 2 then "nd" elseif last == 3 then "rd" else "th"
	return `{rank}{tail}`
end

function Format.parse(text: string): number?
	local number, tail = string.match(string.gsub(text, "[,%s]", "") :: any, "^(%-?%d*%.?%d+)(%a*)$")
	local value = tonumber(number)
	if not value or tail == "" then
		return value
	end
	for group, name in ENDS do
		if string.lower(name) == string.lower(tail :: string) then
			return value * 1000 ^ group
		end
	end
	return nil
end

return Format

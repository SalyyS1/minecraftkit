--!strict
-- @part log | one place for everything that goes wrong on the server: said once, counted, kept for the owner | needs
--
--	Log.warn("Shop", `the item {id} has no price`)     -- yellow line
--	Log.fail("PlayerData", problem)                    -- red line with the place in the code; the game goes on
--	Log.last(20)                                       -- the newest lines as texts, for the command /log
--
-- The same sentence is written once a minute at most, however often it happens; the number stands behind it.
-- Do not put names or texts of players into a log that others can read.
local Log = {}

local KEPT = 200
local PAUSE = 60

type Entry = { text: string, first: number, last: number, count: number, told: number }
local entries: { [string]: Entry } = {}
local order: { Entry } = {}

local function write(who: string, what: string, red: boolean)
	local text = `[{who}] {what}`
	local now = os.clock()
	local entry = entries[text]
	if not entry then
		entry = { text = text, first = now, last = now, count = 0, told = -math.huge }
		entries[text] = entry
		table.insert(order, entry)
		if #order > KEPT then
			entries[(table.remove(order, 1) :: Entry).text] = nil
		end
	end
	entry.count += 1
	entry.last = now
	if now - entry.told < PAUSE then
		return
	end
	entry.told = now
	local line = if entry.count > 1 then `{text} ({entry.count} times)` else text
	if red then
		task.spawn(error, line, 0) -- shows as an error everywhere errors are counted, without stopping the caller
	else
		warn(line)
	end
end

function Log.warn(who: string, what: string)
	write(who, what, false)
end

function Log.fail(who: string, what: string)
	write(who, what, true)
end

-- The newest lines, newest first: "3x [Shop] the item crown has no price".
function Log.last(count: number): { string }
	local sorted = table.clone(order)
	table.sort(sorted, function(a: Entry, b: Entry)
		return a.last > b.last
	end)
	local lines = {}
	for index = 1, math.min(count, #sorted) do
		table.insert(lines, `{sorted[index].count}x {sorted[index].text}`)
	end
	return lines
end

return Log

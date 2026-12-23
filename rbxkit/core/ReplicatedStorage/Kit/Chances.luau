--!strict
-- @part chances | one table of chances that rolls, is shown to the player and can be tested: the numbers cannot lie | needs
-- No Roblox service is used: the server rolls with it, the screen shows it, a test rolls it two million times.
--
--	local EGG = Chances.new({
--		{ id = "cat", weight = 60 },
--		{ id = "fox", weight = 39 },
--		{ id = "dragon", weight = 1, rare = true, once = true },   -- once: gone when the player owns it
--	}, { sure = 50 })                                              -- at the 50th try without a rare one it is certain
--	local now = Chances.now(EGG, { luck = 2, tries = 12, owned = { dragon = false } })   -- for this player, at this moment
--	local won = Chances.pick(now, random:NextNumber())             -- the entry: won.id, won.rare. The number, 0 up to 1, is made on the server
--	for _, line in Chances.show(now) do print(line.id, line.text) end   -- "fox", "37.8641%"
--
-- Luck multiplies the weight of the rare entries and the shown chances change with it. Never multiply the rolled number:
-- with "luck x 2" done that way a thing of 0.01 % came in every second try.
export type Entry = { id: string, weight: number, rare: boolean?, once: boolean? }
export type Table = { entries: { Entry }, sure: number? }
export type State = { luck: number?, tries: number?, owned: { [string]: any }? }
export type Line = { id: string, chance: number, text: string }

local Chances = {}

-- Shown under every list, because rounded numbers rarely add up to exactly 100.
Chances.NOTE = "Probabilities are rounded and may not sum to exactly 100%."

local function sum(entries: { Entry }): number
	local all = 0
	for _, entry in entries do
		all += entry.weight
	end
	return all
end

function Chances.new(list: any, options: { sure: number? }?): Table
	local entries: { Entry } = table.clone(list)
	local seen, rare = {}, false
	for _, entry in entries do
		local weight = entry.weight
		if seen[entry.id] then
			error(`the id "{entry.id}" stands twice in a table of chances`, 2)
		elseif type(weight) ~= "number" or not (weight > 0 and weight < math.huge) then
			error(`"{entry.id}" needs a weight above zero`, 2)
		end
		seen[entry.id] = true
		rare = rare or entry.rare == true
	end
	if #entries == 0 then
		error("a table of chances needs at least one entry", 2)
	end
	local sure = options and options.sure
	if sure and (sure % 1 ~= 0 or sure < 2 or not rare) then
		error("`sure` is a whole number from 2 on, and at least one entry must be rare", 2)
	end
	return table.freeze({ entries = table.freeze(entries), sure = sure }) :: any
end

-- The table as it is for one player at this moment: with his luck, his empty tries, without what he has already.
function Chances.now(all: Table, state: State): Table
	local owned = state.owned or {}
	local certain = all.sure ~= nil and (state.tries or 0) + 1 >= all.sure
	local entries: { Entry } = {}
	for _, entry in all.entries do
		if not (entry.once and owned[entry.id]) then
			table.insert(entries, {
				id = entry.id,
				rare = entry.rare,
				weight = entry.weight * (if entry.rare then math.max(1, state.luck or 1) else 1),
			})
		end
	end
	if certain then
		local best = {}
		for _, entry in entries do
			if entry.rare then
				table.insert(best, entry)
			end
		end
		entries = if #best > 0 then best else entries
	end
	return { entries = entries, sure = all.sure }
end

-- `roll` is a number from 0 up to, but not, 1. nil only when nothing is left to win.
function Chances.pick(now: Table, roll: number): Entry?
	local left = roll * sum(now.entries)
	for _, entry in now.entries do
		left -= entry.weight
		if left < 0 then
			return entry
		end
	end
	return now.entries[#now.entries]
end

-- The rule of Roblox: at least four places behind the first digit that is not zero.
function Chances.percent(chance: number): string
	local value = chance * 100
	if value <= 0 then
		return "0%"
	end
	local places = if value >= 1 then 4 else 4 + math.ceil(-math.log10(value))
	local text = string.format(`%.{math.min(places, 14)}f`, value)
	text = (string.gsub(text, "0+$", ""))
	return (string.gsub(text, "%.$", "")) .. "%"
end

-- What the player must see before he pays, every single result with its number. The highest chance first.
function Chances.show(now: Table): { Line }
	local all, lines: { Line } = sum(now.entries), {}
	for _, entry in now.entries do
		table.insert(lines, { id = entry.id, chance = entry.weight / all, text = Chances.percent(entry.weight / all) })
	end
	table.sort(lines, function(a: Line, b: Line)
		return if a.chance == b.chance then a.id < b.id else a.chance > b.chance
	end)
	return lines
end

-- The sentence about certainty: nil without `sure`.
function Chances.promise(all: Table, tries: number): string?
	if not all.sure then
		return nil
	end
	local left = math.max(1, all.sure - tries)
	return if left == 1 then "The next one is certain to be rare." else `Certain after {left} more tries without a rare one.`
end

-- How often a rare one really comes, counting the certain tries: 1.99 % with `sure = 50` is really 3.14 %.
function Chances.real(all: Table): number
	local rare = 0
	for _, entry in all.entries do
		rare += if entry.rare then entry.weight else 0
	end
	local once = rare / sum(all.entries)
	return if all.sure and once > 0 then once / (1 - (1 - once) ^ all.sure) else once
end

return Chances

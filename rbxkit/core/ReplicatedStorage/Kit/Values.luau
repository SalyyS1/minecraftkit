--!strict
-- @part values | copying, comparing and freezing tables, and the question whether a store can keep a value | needs
-- Small tools for tables that hold saved data. No Roblox service is used.
--
--	Values.same({ a = { 1 } }, { a = { 1 } })          -- true, looks inside
--	Values.copy(table)                                 -- a new table that can be changed
--	Values.frozen(table, old)                          -- a copy nobody can change; unchanged parts are taken from `old`
--	Values.unstorable({ spot = Vector3.zero }, "home") -- "home.spot is a Vector3; a save keeps only ..."
--	Values.expect(ENEMIES, { life = 30, size = Vector3.one }, "Crowd")      -- stops: Crowd: "bat" needs life, for example 30
local Values = {}

local DEEPEST = 30

function Values.copy(value: any): any
	if type(value) ~= "table" then
		return value
	end
	local new = {}
	for key, member in value do
		new[key] = Values.copy(member)
	end
	return new
end

-- The value itself when it can be changed, a copy when a frozen part is inside.
function Values.loose(value: any): any
	if type(value) ~= "table" then
		return value
	elseif table.isfrozen(value) then
		return Values.copy(value)
	end
	for key, member in value do
		local new = Values.loose(member)
		if new ~= member then
			value[key] = new
		end
	end
	return value
end

function Values.same(a: any, b: any): boolean
	if a == b then
		return true
	elseif type(a) ~= "table" or type(b) ~= "table" then
		return false
	end
	for key, member in a do
		if not Values.same(member, b[key]) then
			return false
		end
	end
	for key in b do
		if a[key] == nil then
			return false
		end
	end
	return true
end

-- Same content gives the same table back, so "did it change?" is one comparison: new ~= old.
function Values.frozen(value: any, old: any): any
	if type(value) ~= "table" then
		return value
	end
	local was: { [any]: any } = if type(old) == "table" then old :: any else {}
	if table.isfrozen(was) and Values.same(value, was) then
		return was
	end
	local new = {}
	for key, member in value do
		new[key] = Values.frozen(member, was[key])
	end
	return table.freeze(new)
end

-- nil when a data store keeps the value as it is, otherwise a sentence that names the place.
-- One such value inside a save makes every later save of that player fail, and nobody sees it until the progress is gone.
function Values.unstorable(value: any, place: string, depth: number?): string?
	local kind = type(value)
	if kind == "boolean" or kind == "buffer" or kind == "nil" then
		return nil
	elseif kind == "number" then
		if value > -math.huge and value < math.huge then
			return nil
		end
		return `{place} is not a real number ({value})`
	elseif kind == "string" then
		return if utf8.len(value) then nil else `{place} is a text with broken letters (not UTF-8)`
	elseif kind ~= "table" then
		return `{place} is a {typeof(value)}; a save keeps only numbers, texts, true, false and tables of them`
	elseif (depth or 0) > DEEPEST then
		return `{place} lies too deep, or the table contains itself`
	end
	local names, members = 0, 0
	for key, member in value do
		members += 1
		if type(key) == "string" then
			names += 1
		elseif type(key) ~= "number" then
			return `{place} has a key of the kind {typeof(key)}; use texts, or a list 1, 2, 3`
		end
		local problem = Values.unstorable(key, `a key of {place}`) or Values.unstorable(member, `{place}.{key}`, (depth or 0) + 1)
		if problem then
			return problem
		end
	end
	if names == members or (names == 0 and #value == members) then
		return nil
	end
	return `{place} is a list with gaps, or mixes names and numbers: such a table loses parts in a save. Use texts as keys: [tostring(id)]`
end

-- For tables that a game writes in files of its own (Shared/Content). The modules of the kit take them as `any`, because a
-- table in a file is read-only there and the strict checker refuses it; so what is missing is said here, at the start.
function Values.expect(list: any, example: { [string]: any }, who: string)
	if type(list) ~= "table" or next(list) == nil then
		error(`{who} needs a table with at least one entry`, 3)
	end
	for id, entry in list do
		for field, like in example do
			if type(entry) ~= "table" or typeof(entry[field]) ~= typeof(like) then
				error(`{who}: "{if type(id) == "number" and type(entry) == "table" and entry.id then entry.id else id}" needs {field}, for example {like}`, 3)
			end
		end
	end
end

return Values

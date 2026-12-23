--!strict
-- @part draft | changes a table all or nothing and tells what changed; PlayerData uses it for saves | needs values
--
--	local draft = Draft.new(live, template)
--	local ok, answer, changed, problem = draft:try(function(data) data.coins -= 30 end)
--	draft.picture.coins      -- a frozen picture of the last good state; writing into it is an error
--
-- ok is false in two cases. The function returned `false, reason`: answer is the reason. Or the function broke, waited, or
-- wrote something a store cannot keep: problem is a sentence for the maker of the game. In both cases nothing is changed.
local Values = require("@game/ReplicatedStorage/Kit/Values")

export type Data = { [string]: any }
export type Draft = {
	live: Data,
	picture: Data,
	try: (self: Draft, change: (data: Data) -> ...any) -> (boolean, any, Data, string?),
}

local Draft = {}

-- Fields the template does not know, or of another kind: nearly always a typing mistake.
local function misplaced(template: Data, field: string, value: any): string?
	local start = template[field]
	if string.sub(field, 1, 1) == "_" then
		return nil -- the kit's own notes
	elseif start == nil then
		return `the save has no field "{field}"; add it with its start value to Data/Template.luau`
	elseif value == nil then
		return `"{field}" was removed; set it back to its start value instead`
	elseif start ~= false and type(start) ~= type(value) then
		return `"{field}" would turn from {type(start)} into {type(value)}`
	end
	return nil
end

function Draft.new(live: Data, template: Data): Draft
	local self = { live = live, picture = Values.frozen(live, nil) } :: Draft
	local busy = false

	local function restore()
		for field, value in live do
			if not Values.same(value, self.picture[field]) then
				live[field] = Values.copy(self.picture[field])
			end
		end
		for field, value in self.picture do
			if live[field] == nil then
				live[field] = Values.copy(value)
			end
		end
	end

	-- Checks what is new and makes the next picture. Unchanged parts of the old picture are used again.
	local function check(): (string?, Data)
		local old, new, changed = self.picture, table.clone(self.picture), {}
		for field in old do
			if live[field] == nil then
				local problem = misplaced(template, field, nil)
				if problem then
					return problem, changed
				end
				new[field] = nil
			end
		end
		for field, value in live do
			if not Values.same(value, old[field]) then
				local problem = misplaced(template, field, value) or Values.unstorable(value, field)
				if problem then
					return problem, changed
				end
				live[field] = Values.loose(value) -- somebody may have put a part of a frozen picture in
				new[field] = Values.frozen(value, old[field])
				changed[field] = new[field]
			end
		end
		self.picture = table.freeze(new)
		return nil, changed
	end

	function self:try(change)
		if busy then
			error("a change inside another change of the same save. Inside, use functions that take the data", 3)
		end
		busy = true
		local thread = coroutine.create(change)
		local ran, answer, reason = coroutine.resume(thread, live)
		busy = false
		local problem: string? = nil
		local changed: Data = {}
		if not ran then
			problem = debug.traceback(thread, tostring(answer))
		elseif coroutine.status(thread) ~= "dead" then
			pcall(task.cancel, thread)
			problem = "the function waited; fetch everything before, then change"
		elseif answer == false then
			restore()
			return false, reason, changed, nil
		else
			problem, changed = check()
		end
		if problem then
			restore()
			return false, nil, {}, problem
		end
		return true, answer, changed, nil
	end
	return self
end

return Draft

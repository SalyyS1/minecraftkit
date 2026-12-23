--!strict
-- @part mydata | what this player owns, on his own device: always the newest copy of his save | needs kitmessages, values
--
--	local MyData = require("@game/ReplicatedStorage/Kit/Client/MyData")
--	local stop = MyData.watch("coins", function(new, old)      -- at once when it is known, then after every change
--		label.Text = tostring(new)
--	end)
--	if MyData.ready() then print(MyData.get("coins")) end      -- ready() looks, readyAsync() waits
--
-- The copy cannot be written: what a player may change, he asks for with a message, and the server changes it.
-- Fields under `private` in PlayerData.start never arrive here.
local KitMessages = require("@game/ReplicatedStorage/Kit/KitMessages")
local Values = require("@game/ReplicatedStorage/Kit/Values")

type Watcher = { field: string, call: (new: any, old: any) -> () }

local MyData = {}
local fields: { [string]: any } = {}
local there = false
local watchers: { [Watcher]: boolean } = {}

function MyData.ready(): boolean
	return there
end

-- false when nothing came for `patience` seconds (60 when missing). Then say so on the screen and offer to join again.
function MyData.readyAsync(patience: number?): boolean
	local stop = os.clock() + (patience or 60)
	while not there and os.clock() < stop do
		task.wait()
	end
	return there
end

function MyData.get(field: string): any
	return fields[field]
end

-- Gives back a function that ends the watching.
function MyData.watch(field: string, call: (new: any, old: any) -> ()): () -> ()
	local watcher = { field = field, call = call }
	watchers[watcher] = true
	if there then
		task.spawn(call, fields[field], nil)
	end
	return function()
		watchers[watcher] = nil
	end
end

KitMessages.kitSave:listen(function(changes: { [string]: any }, whole: boolean)
	if not whole and not there then
		return -- a change before the whole save: it is already in the save that comes
	end
	local before = table.clone(fields)
	for field, value in changes do
		fields[field] = Values.frozen(value, before[field])
	end
	there = true
	for watcher in table.clone(watchers) do
		local new, old = fields[watcher.field], before[watcher.field]
		if new ~= old then
			task.spawn(watcher.call, new, old)
		end
	end
end)
KitMessages.kitSaveWanted:send()

return MyData

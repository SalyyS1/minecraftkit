--!strict
-- What a player owns, seen from the server, as one flat list: { ["data.coins"] = 35, ["data.owned.boots"] = true, ... }
-- It looks where games keep such things: attributes of the player, leaderstats, and PlayerData of the kit when the game uses it.
--	local before = Own.read(player)  ...  for _, change in Own.compare(before, Own.read(player)) do print(change.name, change.old, change.new) end
-- Clocks and settings are no property: they never count as a gain. Marks (which coin of the round he has found, his best time) are progress,
-- but nobody can spend them: they are told, and never taken for a reward or a price.
local ServerScriptService = game:GetService("ServerScriptService")

export type List = { [string]: any }
export type Change = { path: string, name: string, old: any, new: any, more: number, kind: string }

local Own = {}

local CLOCK = { "time", "clock", "seconds", "minutes", "lastseen", "last", "joined", "played", "session", "since", "until", "seen", "expires", "endsat", "version", "seed", "ready", "loaded", "ping", "index" }
local SETTING = { "save", "phase", "team", "setting", "volume", "music", "sound", "option", "language", "camera", "tutorial", "step", "hint", "policy", "device", "zone", "place", "area", "guide" }

local MARK = { best = true, fastest = true, record = true, highscore = true, streak = true, steps = true, found = true, visited = true, discovered = true }

local function has(words: { string }, text: string): boolean
	for _, word in words do
		if string.find(text, word, 1, true) then
			return true
		end
	end
	return false
end

-- "data.owned.sea_boots" -> "sea boots"; "@Owns_boots" -> "boots"
function Own.name(path: string): string
	local last = string.match(path, "([^%.]+)$") or path
	if not string.find(last, "%a") then
		last = string.match(path, "([^%.]+)%.[^%.]+$") or last
	end
	last = string.gsub(last, "^@", "")
	last = string.gsub(last, "^[Oo]wns?ed?_?", "")
	last = string.gsub(last, "[_%-]+", " ")
	last = string.gsub(last, "(%l)(%u)", "%1 %2")
	return string.lower(last)
end

-- "goods" is money or a thing, worth a robbery. "clock", "setting" and "mark" are not.
function Own.kind(path: string): string
	local text = string.lower(path)
	if has(SETTING, text) then
		return "setting"
	elseif has(CLOCK, string.lower(string.match(path, "([^%.]+)$") or path)) then
		return "clock"
	end
	local last, holder = string.match(text, "([^%.]+)$") or text, string.match(text, "([^%.]+)%.[^%.]+$") or ""
	if MARK[last] or MARK[holder] or not string.find(last, "%a") then -- "data.found.3:96" is a mark, "data.owned.boots" a thing
		return "mark"
	end
	return "goods"
end

local kitData: any = nil
local function playerData(player: Player): any
	if kitData == nil then
		local kit = ServerScriptService:FindFirstChild("Kit")
		local module = kit and kit:FindFirstChild("PlayerData")
		local ok, found = pcall(function()
			return if module then (require :: any)(module) else false
		end)
		kitData = ok and found or false
	end
	if not kitData or type(kitData.get) ~= "function" then
		return nil
	end
	local ok, data = pcall(kitData.get, player)
	return if ok and type(data) == "table" then data else nil
end

local function flat(list: List, front: string, value: any, depth: number)
	local kind = type(value)
	if kind == "number" or kind == "boolean" then
		list[front] = value
	elseif kind == "string" then
		list[front] = string.sub(value, 1, 60)
	elseif kind == "table" and depth < 5 then
		local count = 0
		for key, member in value do
			count += 1
			if count <= 400 then
				flat(list, `{front}.{key}`, member, depth + 1)
			end
		end
		list[`{front}#`] = count
	end
end

function Own.read(player: Player): List
	local list: List = {}
	for name, value in player:GetAttributes() do
		flat(list, "@" .. name, value, 4)
	end
	local board = player:FindFirstChild("leaderstats")
	if board then
		for _, item in board:GetChildren() do
			if item:IsA("ValueBase") then
				flat(list, "leaderstats." .. item.Name, (item :: any).Value, 4)
			end
		end
	end
	local pack = player:FindFirstChildOfClass("Backpack" :: any)
	for _, holder in { pack, player.Character } :: { any } do
		for _, tool in holder:GetChildren() do
			if tool:IsA("Tool") then
				list["tool." .. tool.Name] = (list["tool." .. tool.Name] or 0) + 1
			end
		end
	end
	local data = playerData(player)
	if data then
		for key, value in data do
			flat(list, "data." .. tostring(key), value, 1)
		end
	end
	return list
end

-- Is the save of the player there? nil when the game does not use PlayerData of the kit.
function Own.loaded(player: Player): boolean?
	if playerData(player) then
		return true
	elseif kitData and player:GetAttribute("Save") ~= nil then -- PlayerData writes there from the first moment on
		return false
	end
	return nil
end

-- What changed, each thing once: the same coins may stand in an attribute, on the board and in the save.
function Own.compare(old: List, new: List): { Change }
	local changes: { Change }, seen: { [string]: boolean } = {}, {}
	local function add(path: string, before: any, after: any)
		if before == after or string.sub(path, -1) == "#" then
			return
		end
		local name, more = Own.name(path), 0
		if type(after) == "number" or type(before) == "number" then
			more = (if type(after) == "number" then after else 0) - (if type(before) == "number" then before else 0)
		elseif after == true or before == true then
			more = if after == true then 1 else -1
		elseif before == nil then
			more = 1
		elseif after == nil then
			more = -1
		end
		local key = `{name}/{more}`
		if not seen[key] then
			seen[key] = true
			local kind = Own.kind(path)
			if more == 0 and kind == "goods" then
				kind = "word" -- a text that changed, or a number that appeared with the value nothing
			end
			table.insert(changes, { path = path, name = name, old = before, new = after, more = more, kind = kind })
		end
	end
	local paths = {}
	for path in new do
		table.insert(paths, path)
	end
	for path in old do
		if new[path] == nil then
			table.insert(paths, path)
		end
	end
	table.sort(paths, function(a, b) -- the save tells more than the board
		local x, y = string.sub(a, 1, 5) == "data.", string.sub(b, 1, 5) == "data."
		return if x ~= y then x else a < b
	end)
	for _, path in paths do
		add(path, old[path], new[path])
	end
	return changes
end

return Own

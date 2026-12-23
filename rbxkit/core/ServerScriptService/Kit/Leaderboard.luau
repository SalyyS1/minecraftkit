--!strict
-- @part leaderboard | the best players of all servers, for ever or of this week: written rarely, read from a cache | needs log, playerdata, season, state
--
--	local Wins = Leaderboard.new("Wins", { top = 20 })                 -- { top = 20, length = 7 * 86400 } begins anew every week
--	Wins:put(player, data.wins)                                         -- as often as you like; stored when he leaves or after a minute
--	for _, line in Wins:list() do print(line.rank, line.name, line.value) end          -- at most two minutes old
--	Leaderboard.stats({ { "Wins", function(data) return data.wins end } })              -- the list of Roblox at the top right
--
-- Devices read the attribute "List" (JSON) of ReplicatedStorage.State.Leaderboards.Wins.
-- `put` a value from the save, never one a device has sent. Whole numbers only; for giant numbers use { big = true }.
-- In Creator Hub the store "Wins" can be shown as "Friends" and "Global" in the player list, without any own screen.
local DataStoreService = game:GetService("DataStoreService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local UserService = game:GetService("UserService")
local Season = require("@game/ReplicatedStorage/Kit/Season")
local Log = require("./Log")
local PlayerData = require("./PlayerData")
local State = require("./State")

export type Line = { rank: number, userId: number, name: string, value: number }
export type Options = { top: number?, every: number?, length: number?, big: boolean? }
export type Board = {
	put: (self: Board, player: Player, value: number) -> (),
	list: (self: Board) -> { Line },
	removeAsync: (self: Board, userId: number) -> boolean,
}

local SCALE = 1e13 -- giant numbers are kept as their logarithm

local Leaderboard = {}
local names: { [number]: string } = {}

local function askNames(ids: { number })
	local missing = {}
	for _, id in ids do
		if not names[id] then
			table.insert(missing, id)
		end
	end
	if #missing == 0 then
		return
	end
	local ok, infos = pcall(function()
		return UserService:GetUserInfosByUserIdsAsync(missing) -- one request for all of them
	end)
	for _, info: any in if ok then infos else {} do
		names[info.Id] = info.DisplayName
	end
end

function Leaderboard.new(title: string, options: Options?): Board
	local given: Options = options or {}
	local top, length = given.top or 20, given.length
	local waiting: { [number]: number }, stored: { [number]: number } = {}, {}
	local lines: { Line } = {}
	local shown = State.of("Leaderboards")
	local folder = Instance.new("Folder")
	folder.Name = title
	folder:SetAttribute("List", "[]")
	folder.Parent = shown
	local current, store = -1, nil :: OrderedDataStore?
	local studio: { [number]: number } = {}

	-- The store of this week, or the one for ever.
	local function open(): OrderedDataStore?
		local number = if length then Season.window(os.time(), length).number else 0
		if number ~= current then
			current, stored = number, {}
			if not RunService:IsStudio() then
				store = DataStoreService:GetOrderedDataStore(if length then `{title}_{number}` else title)
			end
		end
		return store
	end
	local function code(value: number): number
		return if given.big then math.floor(math.log(value + 1) * SCALE) else value
	end
	local function decode(value: number): number
		return if given.big then math.floor(math.exp(value / SCALE) - 1 + 0.5) else value
	end
	local function writeAsync(id: number)
		local value, target = waiting[id], open()
		waiting[id] = nil
		if not value or stored[id] == value then
			return
		elseif not target then
			studio[id] = value
			return
		end
		local ok, problem = pcall(function()
			target:SetAsync(tostring(id), code(value))
		end)
		if ok then
			stored[id] = value
		else
			waiting[id] = waiting[id] or value -- again in the next round
			Log.warn("Leaderboard", `{title} could not be written: {problem}`)
		end
	end
	local function readAsync()
		local target, entries = open(), {} :: { { id: number, value: number } }
		if target then
			local ok, page = pcall(function()
				return target:GetSortedAsync(false, math.min(100, top)):GetCurrentPage()
			end)
			if not ok then
				return Log.warn("Leaderboard", `{title} could not be read: {page}`) -- the old list stays
			end
			for _, entry: any in page do
				table.insert(entries, { id = tonumber(entry.key) or 0, value = decode(entry.value) })
			end
		else
			for id, value in studio do
				table.insert(entries, { id = id, value = value })
			end
			table.sort(entries, function(a: any, b: any)
				return a.value > b.value
			end)
		end
		local ids = {}
		for _, entry in entries do
			table.insert(ids, entry.id)
		end
		askNames(ids)
		local new: { Line } = {}
		for rank, entry in entries do
			table.insert(new, { rank = rank, userId = entry.id, name = names[entry.id] or "Player", value = entry.value })
		end
		lines = new
		folder:SetAttribute("List", HttpService:JSONEncode(new))
	end

	local board = {} :: Board
	function board:put(player, value)
		if value ~= value or value < 0 then
			error(`{title}: {value} is no value for a leaderboard`, 2)
		end
		names[player.UserId] = player.DisplayName
		waiting[player.UserId] = math.floor(if given.big then value else math.min(value, 2 ^ 53))
	end
	function board:list()
		return lines
	end
	function board:removeAsync(userId)
		local target = open()
		waiting[userId], studio[userId] = nil, nil
		return target == nil or (pcall(function()
			target:RemoveAsync(tostring(userId))
		end))
	end

	Players.PlayerRemoving:Connect(function(player)
		writeAsync(player.UserId)
	end)
	game:BindToClose(function()
		for id in table.clone(waiting) do
			writeAsync(id)
		end
	end)
	task.spawn(function()
		task.wait(5)
		while true do
			readAsync()
			for _ = 1, math.max(1, (given.every or 120) // 60) do
				task.wait(60)
				for id in table.clone(waiting) do
					writeAsync(id)
					task.wait(0.5)
				end
			end
		end
	end)
	return board
end

-- The small list of Roblox at the top right: names in the order they shall stand, numbers from the save.
function Leaderboard.stats(columns: { { any } })
	local function show(player: Player, data: PlayerData.Data)
		local folder = player:FindFirstChild("leaderstats")
		if not folder then
			folder = Instance.new("Folder")
			folder.Name = "leaderstats" -- exactly this name
			for _, column in columns do
				local value = Instance.new("IntValue")
				value.Name = column[1]
				value.Parent = folder
			end
			folder.Parent = player
		end
		for _, column in columns do
			local value = (folder :: Instance):FindFirstChild(column[1]) :: IntValue?
			if value then
				value.Value = math.floor(math.min(column[2](data) or 0, 2 ^ 53))
			end
		end
	end
	PlayerData.onLoaded(show)
	PlayerData.onChanged("*", show)
end

return Leaderboard

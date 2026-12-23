--!strict
-- @part playerdata | what a player keeps between visits: opened once, changed all or nothing, saved safely | needs draft, kitmessages, log, profilestore, values
-- The only file that knows ProfileStore. Start it first, before every service that uses it:
--
--	PlayerData.start({
--		store = "Players",                        -- never change it once people play: all would start from zero
--		template = { coins = 0, items = {} },     -- every field of a save with its start value (Data/Template.luau)
--		migrations = {},                          -- [1] turns saves of version 1 into version 2; add, never edit
--		private = { "notes" },                    -- never sent to the player's device
--	})
--	local data = PlayerData.get(player)           -- to look at, cannot be written; nil while the save is not open
--	local ok, say = PlayerData.update(player, function(save)
--		if save.coins < 30 then
--			return false, "You need 30 coins."    -- false: the save stays as it was
--		end
--		save.coins -= 30
--		save.items.boots = 1
--	end)
--
-- The function of `update` never waits. When it breaks, waits, or writes something a store cannot keep, nothing is changed.
-- In Studio the saves are a play copy in memory; real players are never touched.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local KitMessages = require("@game/ReplicatedStorage/Kit/KitMessages")
local Values = require("@game/ReplicatedStorage/Kit/Values")
local Draft = require("./Draft")
local Log = require("./Log")
local ProfileStore = require("./Libraries/ProfileStore") :: any

export type Data = Draft.Data
export type Settings = {
	store: string,
	template: any, -- every field with its start value
	migrations: { (data: Data) -> () }?,
	private: { string }?,
	realSavesInStudio: boolean?, -- only to look into a problem of real players; tests would write into their saves
}
type Save = { profile: any, draft: Draft.Draft, over: string } -- over: what the player reads when the session ends

local PlayerData = {}
PlayerData.CLOSED = "One moment please, your save is still opening."
PlayerData.BROKEN = "That did not work. Nothing was changed."

local PATIENCE = 90 -- seconds until a save counts as "could not be read"
local AGAIN = 6 -- seconds between two tries to write

local settings: Settings
local store: any = nil
local saves: { [Player]: Save } = {}
local listening: { [Player]: boolean } = {} -- devices that asked for the save
local loaded: { (player: Player, data: Data, isNew: boolean) -> () } = {}
local leaving: { (player: Player, data: Data) -> () } = {}
local watchers: { { field: string, call: (player: Player, new: any, old: any) -> () } } = {}
local posts: { [string]: (data: Data, letter: any, player: Player) -> ...any } = {}
local needs: { { field: string, example: any, who: string } } = {}

local function key(userId: number): string
	return `User_{userId}` -- by this pattern Roblox can delete the data of a player who asks for it
end

local function public(fields: Data): Data
	local list = {}
	for field, value in fields do
		if string.sub(field, 1, 1) ~= "_" and not table.find(settings.private or {}, field) then
			list[field] = value
		end
	end
	return list
end

-- Runs `change` on the save, all or nothing. true and what it returned, or false and a sentence for the player.
function PlayerData.update(player: Player, change: (data: Data) -> ...any): (boolean, any)
	local save = saves[player]
	if not save or not save.profile:IsActive() then
		return false, PlayerData.CLOSED
	end
	local old = save.draft.picture
	local ok, answer, changed, problem = save.draft:try(change)
	if problem then
		Log.fail("PlayerData", problem)
	end
	if not ok then
		return false, if answer == nil then PlayerData.BROKEN else answer
	end
	local shown = public(changed)
	if listening[player] and next(shown) ~= nil then
		KitMessages.kitSave:send(player, shown, false)
	end
	for _, watcher in watchers do
		if watcher.field == "*" and next(changed) ~= nil then
			task.spawn(watcher.call, player, save.draft.picture, old)
		elseif changed[watcher.field] ~= nil then
			task.spawn(watcher.call, player, changed[watcher.field], old[watcher.field])
		end
	end
	return true, answer
end

function PlayerData.get(player: Player): Data?
	local save = saves[player]
	return if save then save.draft.picture else nil
end

local function refuse(player: Player, why: string)
	if player.Parent == Players then
		player:SetAttribute("Save", "failed")
		player:Kick(why)
	end
end

-- Old saves become new ones, step by step. When a step breaks, the save stays exactly as it was.
local function migrate(profile: any): string?
	local migrations = settings.migrations or {}
	local newest = #migrations + 1
	local version = profile.Data._version or 1
	if version > newest then
		return "This server runs an older version of the game than your save. Please join again."
	end
	for step = version, newest - 1 do
		local ok, problem = pcall(migrations[step] :: any, profile.Data)
		if not ok then
			profile.Data = Values.copy(profile.LastSavedData)
			Log.fail("PlayerData", `migration {step} broke: {problem}`)
			return "Your save could not be updated. Nothing is lost, we are looking into it."
		end
	end
	profile.Data._version = newest
	profile:Reconcile() -- fields that were added to the template later
	return nil
end

local function open(player: Player)
	player:SetAttribute("Save", "opening") -- a loading screen can show it: opening, waiting, open, failed
	local begun = os.clock()
	task.delay(8, function()
		if player:GetAttribute("Save") == "opening" then
			player:SetAttribute("Save", "waiting") -- mostly for the last server, which still writes
		end
	end)
	local profile = store:StartSessionAsync(key(player.UserId), {
		Cancel = function()
			return player.Parent ~= Players or os.clock() - begun > PATIENCE
		end,
	})
	if not profile then
		-- "Could not be read" is not "new": nothing is written, and the player keeps what he had.
		return refuse(player, "Your save could not be opened. Nothing is lost, please join again in a minute.")
	end
	local problem = migrate(profile)
	if problem or player.Parent ~= Players then
		profile:EndSession()
		return refuse(player, problem or "")
	end
	profile:AddUserId(player.UserId)
	local save: Save = {
		profile = profile,
		draft = Draft.new(profile.Data, settings.template),
		over = "Your save was opened on another server. Please join again.",
	}
	saves[player] = save
	profile.OnLastSave:Connect(function(reason)
		if reason == "Shutdown" then
			save.over = "This server is closing. Your progress is saved, please join again."
		end
		for _, call in leaving do
			PlayerData.update(player, function(data)
				call(player, data)
			end)
		end
	end)
	profile.OnSessionEnd:Connect(function()
		saves[player] = nil
		refuse(player, save.over)
	end)
	if listening[player] then
		KitMessages.kitSave:send(player, public(save.draft.picture), true)
	end
	player:SetAttribute("Save", "open")
	for _, call in loaded do
		task.spawn(call, player, save.draft.picture, profile.SessionLoadCount == 1)
	end
	profile:MessageHandler(function(message: any, processed: () -> ())
		local handler = posts[tostring(message.kind)]
		if not handler then
			return
		end
		local ok = PlayerData.update(player, function(data)
			return handler(data, message.letter, player)
		end)
		if ok then
			processed() -- the goods and "this letter was read" are written in the same step
		end
	end)
end

function PlayerData.start(given: Settings)
	settings = given
	local problem = Values.unstorable(given.template, "Template")
	for field in given.template do
		if string.sub(field, 1, 1) == "_" then
			problem = `Template: "{field}" begins with _ , such names belong to the kit`
		end
	end
	if problem then
		error(problem)
	end
	for _, need in needs do
		PlayerData.need(need.field, need.example, need.who)
	end
	local template = Values.copy(given.template)
	template._version = #(given.migrations or {}) + 1
	store = ProfileStore.New(given.store, template)
	if RunService:IsStudio() and not given.realSavesInStudio then
		store = store.Mock
	end
	ProfileStore.OnOverwrite:Connect(function(_, name)
		Log.fail("PlayerData", `{name} held something that is no save of this game and was replaced; old versions stay readable for 30 days`)
	end)
	KitMessages.kitSaveWanted:listen(function(player)
		listening[player] = true
		if saves[player] then
			KitMessages.kitSave:send(player, public(saves[player].draft.picture), true)
		end
	end)
	Players.PlayerRemoving:Connect(function(player)
		listening[player] = nil
		if saves[player] then
			saves[player].profile:EndSession() -- first of all: the next server is waiting for this
		end
	end)
	Players.PlayerAdded:Connect(open)
	for _, player in Players:GetPlayers() do
		task.spawn(open, player)
	end
end

-- Waits until the save is open. false when the player left or the save could not be read.
function PlayerData.readyAsync(player: Player): boolean
	while not saves[player] and player.Parent == Players do
		task.wait(0.1)
	end
	return saves[player] ~= nil
end

-- For every save that opens, also for those that are open already.
function PlayerData.onLoaded(call: (player: Player, data: Data, isNew: boolean) -> ())
	table.insert(loaded, call)
	for player, save in saves do
		task.spawn(call, player, save.draft.picture, save.profile.SessionLoadCount == 1)
	end
end

-- The last chance to write, right before the final save: `call(player, data)` may change data, but not wait.
function PlayerData.onLeaving(call: (player: Player, data: Data) -> ())
	table.insert(leaving, call)
end

-- After every change of this field; "*" is every change, then new and old are the whole save.
function PlayerData.onChanged(field: string, call: (player: Player, new: any, old: any) -> ())
	table.insert(watchers, { field = field, call = call })
end

-- Saves and waits until the copy in the store passes the test. The only proof that something is safe.
function PlayerData.storedAsync(player: Player, test: (saved: Data) -> boolean, patience: number?): boolean
	local save = saves[player]
	if not save then
		return false
	end
	local profile = save.profile
	local stop = os.clock() + (patience or 30)
	while not test(profile.LastSavedData) and os.clock() < stop do
		local done = false
		local link = profile.OnAfterSave:Connect(function()
			done = true
		end)
		if profile:IsActive() then
			profile:Save()
		end
		local again = math.min(stop, os.clock() + AGAIN)
		while not done and os.clock() < again do
			task.wait()
		end
		link:Disconnect()
	end
	return test(profile.LastSavedData)
end

-- false while the stores of Roblox do not work: sell nothing then.
function PlayerData.healthy(): boolean
	return RunService:IsStudio() or (ProfileStore.DataStoreState == "Access" and not ProfileStore.IsCriticalState)
end

-- A letter into the save of anybody, also of somebody who is not playing. Tries until it is written.
function PlayerData.postAsync(userId: number, kind: string, letter: any): boolean
	return store:MessageAsync(key(userId), { kind = kind, letter = letter })
end

-- What happens with such a letter: `handler(data, letter, player)` runs like an update; `return false` keeps the letter.
function PlayerData.onPost(kind: string, handler: (data: Data, letter: any, player: Player) -> ...any)
	posts[kind] = handler
end

-- For modules that keep something: stops the start with a clear sentence when the template lacks their field.
function PlayerData.need(field: string, example: any, who: string)
	if not settings then
		table.insert(needs, { field = field, example = example, who = who })
	elseif type(settings.template[field]) ~= type(example) then
		local shown = if type(example) == "table" then "\{\}" else tostring(example)
		error(`{who} needs the field {field} = {shown} in Data/Template.luau`, 0)
	end
end

return PlayerData

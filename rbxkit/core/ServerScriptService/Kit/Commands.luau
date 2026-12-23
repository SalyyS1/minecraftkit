--!strict
-- @part commands | words in the chat for the owner: give, kick, log; nobody else can use them | needs kitmessages, log, playerdata
--
--	Commands.start()                                                    -- the owner of the game; in Studio everybody
--	Commands.start({ owners = { 123 }, ranks = { [4567] = 200 } })      -- more people, or a rank in a group from 200 on
--	Commands.add("give", "give NAME AMOUNT", function(by, words)
--		local player, amount = Commands.player(words[1]), Format.parse(words[2] or "")
--		if not player or not amount then return "give NAME AMOUNT" end
--		Wallet.earn(player, "coins", amount, "Gameplay", "owner")
--		return `{player.Name} got {amount}`
--	end)
--
-- They are TextChatCommands: the only kind that still works when Roblox hides chat texts from scripts (May 2027). The answer
-- goes to the output of the server (F9 in the game) and as the message kitAnswer to the person who asked.
-- Never build a command that writes to other players: messages outside the official chat cost games their place.
local GroupService = game:GetService("GroupService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TextChatService = game:GetService("TextChatService")
local KitMessages = require("@game/ReplicatedStorage/Kit/KitMessages")
local Log = require("./Log")
local PlayerData = require("./PlayerData")

export type Settings = { owners: { number }?, ranks: { [number]: number }? }

local Commands = {}
local allowed: { [number]: boolean } = {}
local settings: Settings = {}
local helps: { string } = {}

local function rankAsync(player: Player, group: number): number
	local ok, answer: any = pcall(function()
		return GroupService:GetRolesInGroupAsync(player.UserId, group)
	end)
	local best = 0
	if ok and answer.IsMember then
		for _, role in answer.Roles do
			best = math.max(best, role.Rank)
		end
	end
	return best
end

-- "No" is the answer whenever something is unclear.
function Commands.mayAsync(player: Player): boolean
	if RunService:IsStudio() or table.find(settings.owners or {}, player.UserId) then
		return true
	elseif game.CreatorType == Enum.CreatorType.User then
		if player.UserId == game.CreatorId then
			return true
		end
	elseif rankAsync(player, game.CreatorId) >= 255 then
		return true
	end
	for group, rank in settings.ranks or {} do
		if rankAsync(player, group) >= rank then
			return true
		end
	end
	return false
end

-- Finds somebody on this server by the beginning of the name; nil when nobody or more than one fits.
function Commands.player(word: string?): Player?
	local found: Player? = nil
	for _, player in Players:GetPlayers() do
		local name, wanted = string.lower(player.Name), string.lower(word or "?")
		if name == wanted then
			return player
		elseif string.sub(name, 1, #wanted) == wanted then
			if found then
				return nil
			end
			found = player
		end
	end
	return found
end

-- `run(by, words)` returns a sentence. An error in it is told to the owner and does not stop anything.
function Commands.add(name: string, help: string, run: (by: Player, words: { string }) -> string?)
	local command = Instance.new("TextChatCommand")
	command.Name = `{string.upper(string.sub(name, 1, 1))}{string.sub(name, 2)}Command`
	command.PrimaryAlias = `/{name}`
	command.AutocompleteVisible = false -- other players need not know it
	table.insert(helps, `/{help}`)
	command.Triggered:Connect(function(source, text)
		local player = Players:GetPlayerByUserId(source.UserId)
		if not player or not allowed[player.UserId] then
			return
		end
		local words = string.split(string.gsub(text, "%s+", " ") :: any, " ")
		table.remove(words, 1)
		local ok, answer = pcall(run, player, words)
		if not ok then
			Log.fail("Commands", `/{name}: {answer}`)
			answer = "That did not work, see /log."
		end
		if answer then
			print(`[Commands] {player.Name}: {text} -> {answer}`)
			KitMessages.kitAnswer:send(player, string.sub(answer, 1, 4000))
		end
	end)
	command.Parent = TextChatService
end

function Commands.start(given: Settings?)
	settings = given or {}
	local function join(player: Player)
		allowed[player.UserId] = Commands.mayAsync(player) or nil
	end
	Players.PlayerAdded:Connect(join)
	Players.PlayerRemoving:Connect(function(player)
		allowed[player.UserId] = nil
	end)
	for _, player in Players:GetPlayers() do
		task.spawn(join, player)
	end
	Commands.add("commands", "commands", function()
		return table.concat(helps, "   ")
	end)
	Commands.add("log", "log", function()
		return table.concat(Log.last(10), "\n")
	end)
	Commands.add("set", "set NAME FIELD VALUE  (numbers of a save)", function(_, words)
		local player, field, value = Commands.player(words[1]), words[2], tonumber(words[3] or "")
		if not player or not field or not value then
			return "set NAME FIELD VALUE"
		end
		local ok, say = PlayerData.update(player, function(data)
			if type(data[field]) ~= "number" then
				return false, `the save has no number "{field}"`
			end
			data[field] = value
		end)
		return if ok then `{player.Name}: {field} = {value}` else say
	end)
	Commands.add("kick", "kick NAME", function(_, words)
		local player = Commands.player(words[1])
		if player then
			player:Kick("You were removed by the owner of this game.")
		end
		return if player then `{player.Name} is gone` else "kick NAME"
	end)
end

return Commands

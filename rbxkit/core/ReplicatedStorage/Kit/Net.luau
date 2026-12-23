--!strict
-- @part net | every message between server and players in one list, each value checked, each player limited | needs checks
-- One table per game names all messages; both sides require it (src/ReplicatedStorage/Shared/Messages.luau):
--
--	local Net = require("@game/ReplicatedStorage/Kit/Net")
--	return Net.define({
--		buy = { from = "client", rate = 4, args = { Net.id(24), Net.whole(1, 99) } }, -- at most 4 a second and player
--		notice = { from = "server", args = { Net.text(80) } },
--		aim = { from = "client", rate = 20, unreliable = true, args = { Net.direction() } }, -- may get lost, never waits
--		price = { from = "client", rate = 2, answer = true, args = { Net.id(24) } }, -- the server answers
--	})
--
--	server   Messages.buy:listen(function(player, item, amount) end)    Messages.notice:send(player, "Hello")
--	         Messages.notice:sendAll("Hello")                           Messages.notice:sendNear(position, 60, "Boom")
--	player   Messages.buy:send("apple", 3)                              Messages.notice:listen(function(text) end)
--	         local ok, coins = Messages.price:askAsync("apple")         -- the server can never ask a player
--
-- A message with a wrong value, with too many values or sent too often never reaches your function.
-- What Net cannot know: may THIS player buy this now? That question belongs into the service.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Checks = require("./Checks")

export type Check = Checks.Check
export type Message = {
	from: "client" | "server",
	args: { Check }?,
	rate: number?, -- messages per second and player, 5 when missing
	burst: number?, -- so many at once after a pause, as many as `rate` when missing
	unreliable: boolean?, -- for things that are old after a moment: may get lost, up to 1,000 bytes
	answer: boolean?, -- the function on the server returns something
}
export type Line = {
	listen: (self: Line, handler: (...any) -> ...any) -> (),
	send: (self: Line, ...any) -> (),
	sendAll: (self: Line, ...any) -> (),
	sendNear: (self: Line, position: Vector3, radius: number, ...any) -> (),
	askAsync: (self: Line, ...any) -> (boolean, ...any),
}
export type Description = {
	name: string,
	from: string,
	rate: number,
	burst: number,
	unreliable: boolean,
	answer: boolean,
	heard: boolean, -- somebody on this side listens
	args: { Check },
	say: string,
}

local SERVER = RunService:IsServer()
local SIDE = if SERVER then "server" else "client"
local PATIENCE = 30 -- seconds a player waits for the list and for an answer
local ROOM = 900 -- bytes; Roblox throws unreliable messages above 1,000 away without a word

local Net = {
	text = Checks.text,
	id = Checks.id,
	whole = Checks.whole,
	number = Checks.number,
	flag = Checks.flag,
	oneOf = Checks.oneOf,
	list = Checks.list,
	bytes = Checks.bytes,
	vector = Checks.vector,
	direction = Checks.direction,
	object = Checks.object,
	optional = Checks.optional,
	either = Checks.either,
	any = Checks.any,
}

local known: { [string]: Message } = {}
local heard: { [string]: boolean } = {}
local dropped: { [string]: { [string]: number } } = {}
local told: { [string]: number } = {}
local budgets: { [Player]: { [string]: { left: number, at: number } } } = {}

-- Counts what was thrown away and shows it: in Studio once a second, on a live server once a minute per message.
local function drop(name: string, reason: string, detail: string)
	local counts = dropped[name] or {}
	dropped[name] = counts
	counts[reason] = (counts[reason] or 0) + 1
	if os.clock() - (told[name] or -math.huge) > (if RunService:IsStudio() then 1 else 60) then
		told[name] = os.clock()
		warn(`[Net] {name} was dropped, {reason}: {detail} ({counts[reason]} times so far)`)
	end
end

-- nil when all values fit, otherwise a sentence.
local function misfit(message: Message, count: number, values: { any }): string?
	local checks = message.args or {}
	if count > #checks then
		return `{count} values instead of {#checks}`
	end
	for index, check in checks do
		if not check.test(values[index]) then
			return `value {index} must be {check.say}`
		end
	end
	return nil
end

-- A bucket per player and message: it fills with `rate` per second and holds `burst`.
local function mayPass(name: string, message: Message, player: Player): boolean
	local rate = message.rate or 5
	local full = message.burst or math.max(1, rate)
	local mine = budgets[player] or {}
	budgets[player] = mine
	local bucket = mine[name] or { left = full, at = os.clock() }
	mine[name] = bucket
	bucket.left = math.min(full, bucket.left + (os.clock() - bucket.at) * rate)
	bucket.at = os.clock()
	if bucket.left < 1 then
		return false
	end
	bucket.left -= 1
	return true
end

local function guarded(name: string, message: Message, handler: (...any) -> ...any): (player: Player, ...any) -> ...any
	return function(player, ...)
		if player.Parent ~= Players then
			return nil -- a late message of somebody who has left
		elseif not mayPass(name, message, player) then
			drop(name, "sent too often", `{player.Name}, allowed are {message.rate or 5} a second`)
			return nil
		end
		local wrong = misfit(message, select("#", ...), { ... })
		if wrong then
			drop(name, "wrong values", `{player.Name}: {wrong}`)
			return nil
		end
		return handler(player, ...)
	end
end

local function line(name: string, message: Message, remote: any): Line
	-- Mistakes of our own side are told at once, here and not on the far side.
	local function fits(...: any): boolean
		if message.from ~= SIDE then
			error(`{name} goes from the {message.from}; this side can only listen to it`, 3)
		end
		local wrong = misfit(message, select("#", ...), { ... })
		if wrong then
			warn(`[Net] {name} was sent with wrong values: {wrong}`)
			return SERVER -- the far side is a player's screen: better a wrong text than none
		elseif message.unreliable and Checks.size({ ... }) > ROOM then
			drop(name, "too big", `about {Checks.size({ ... })} bytes, an unreliable message carries {ROOM}`)
			return false
		end
		return true
	end
	local self = {} :: Line
	function self:listen(handler)
		if message.from == SIDE then
			error(`{name} goes from the {message.from}; the other side listens to it`, 2)
		end
		heard[name] = true
		if not SERVER then
			remote.OnClientEvent:Connect(handler)
		elseif message.answer then
			remote.OnServerInvoke = guarded(name, message, handler)
		else
			remote.OnServerEvent:Connect(guarded(name, message, handler))
		end
	end
	function self:send(...)
		if SERVER and fits(select(2, ...)) then
			remote:FireClient(...)
		elseif not SERVER and fits(...) then
			remote:FireServer(...)
		end
	end
	function self:sendAll(...)
		if fits(...) then
			remote:FireAllClients(...)
		end
	end
	function self:sendNear(position, radius, ...)
		if fits(...) then
			for _, player in Players:GetPlayers() do
				local character = player.Character
				if character and (character:GetPivot().Position - position).Magnitude <= radius then
					remote:FireClient(player, ...)
				end
			end
		end
	end
	-- true and what the server returned; false after an error of the server or 30 seconds. A refused question gives nil.
	function self:askAsync(...)
		if SERVER or not message.answer then
			error(`{name}: only a player can ask, and only a message with answer = true`, 2)
		elseif not fits(...) then
			return false
		end
		local asking, answer = coroutine.running(), nil :: any
		local function finish(...: any)
			if not answer then
				answer = table.pack(...)
				if coroutine.status(asking) == "suspended" then
					task.spawn(asking)
				end
			end
		end
		task.spawn(function(...: any)
			finish(pcall(remote.InvokeServer, remote, ...))
		end, ...)
		task.delay(PATIENCE, finish, false)
		if not answer then
			coroutine.yield()
		end
		return table.unpack(answer, 1, answer.n)
	end
	return self
end

function Net.define(messages: { [string]: Message }, folderName: string?): { [string]: Line }
	local title = folderName or "Messages"
	local folder = if SERVER then Instance.new("Folder") else ReplicatedStorage:WaitForChild(title, PATIENCE)
	if not folder then
		error(`ReplicatedStorage.{title} did not arrive: the server script must require the list of messages too`)
	end
	local lines: { [string]: Line } = {}
	for name, message in messages do
		if message.answer and (message.from == "server" or message.unreliable) then
			error(`{name}: only a player may ask for an answer; the server must never wait for a player`)
		elseif known[name] then
			error(`The message {name} exists twice`)
		end
		for _, check in message.args or {} do
			if check.kind == "any" and message.from == "client" then
				error(`{name}: a message of a player must say exactly what it carries, "any" is not allowed`)
			end
		end
		known[name] = message
		if SERVER then
			local class = if message.answer then "RemoteFunction" elseif message.unreliable then "UnreliableRemoteEvent" else "RemoteEvent"
			local made: Instance = Instance.new(class :: any)
			made.Name = name
			made.Parent = folder
		end
		local remote = folder:WaitForChild(name, PATIENCE)
		if not remote then
			error(`The server does not know the message {name}`)
		end
		lines[name] = line(name, message, remote)
	end
	if SERVER then
		folder.Name = title
		folder.Parent = ReplicatedStorage
	end
	local strict = setmetatable(lines, {
		__index = function(_, name)
			error(`There is no message "{name}" in the list`, 2)
		end,
	})
	return table.freeze(strict) :: any
end

-- All messages as data. A test reads it to send every message with every kind of wrong value.
function Net.describe(): { Description }
	local list: { Description } = {}
	for name, message in known do
		local words = {}
		for _, check in message.args or {} do
			table.insert(words, check.say)
		end
		local rate = message.rate or 5
		local who = if message.from == "client" then `from a player, at most {rate} a second` else "from the server"
		table.insert(list, {
			name = name,
			from = message.from,
			rate = rate,
			burst = message.burst or math.max(1, rate),
			unreliable = message.unreliable == true,
			answer = message.answer == true,
			heard = heard[name] == true,
			args = message.args or {},
			say = `{name}: {who}{if #words > 0 then ": " .. table.concat(words, "; ") else ", without values"}`,
		})
	end
	table.sort(list, function(a: Description, b: Description)
		return a.name < b.name
	end)
	return list
end

-- { buy = { ["wrong values"] = 3 } }: what was thrown away since the start.
function Net.dropped(): { [string]: { [string]: number } }
	return dropped
end

Players.PlayerRemoving:Connect(function(player)
	budgets[player] = nil
end)

return Net

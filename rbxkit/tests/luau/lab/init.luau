--!nonstrict
-- The test lab: Roblox servers made of plain Luau, so that the modules of the kit run without the engine and without a
-- network. Time is not real, stores and servers can fail on purpose, two servers can share one save.
--
--	local Lab = require("./lab")
--	local world = Lab.world()                              -- the cloud that all servers share
--	local server = world:server()                          -- one game server; world:server({ studio = true })
--	local PlayerData = server.require("@game/ServerScriptService/Kit/PlayerData")
--	local ana = server:join(1, "Ana")                      -- a player with a figure
--	server:hear(ana, "buy", "apple", 3)                    -- a message from her device, honest or forged
--	world:run(5)                                           -- five seconds of the game
--	world.fault = function(request) return "fails" end     -- also "stored, says failed", "dies before", "dies after"
--	server:leave(ana)     server:die()     server:close()
--
-- What it cannot show: physics, pictures, real delays. That needs r-engine or Studio.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local Clock = require("@self/clock")
local Things = require("@self/things")
local Services = require("@self/services")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame
local state = Things.state

-- Enums that are newer than the list of Lune.
local function item(enum: string, name: string, value: number)
	return setmetatable({ Name = name, Value = value }, { kind = "EnumItem", __tostring = function() return `Enum.{enum}.{name}` end })
end
local Enum = setmetatable({ PlayerPresence = { Loading = item("PlayerPresence", "Loading", 0), Connected = item("PlayerPresence", "Connected", 1) } }, { __index = roblox.Enum :: any })

local Lab = {}

Things.playing = Enum.PlayerPresence.Connected -- a player whose advert is over

-- What the lab knows about an object: state(player).kicked, .buys, .policy ...
function Lab.state(object)
	return state[object]
end

-- The folder that plays the part of `game`: core/ of the kit. A game puts its own src/ before it.
Lab.core = string.match((string.gsub(debug.info(1, "s"), "\\", "/")), "^(.*)/tests/luau/lab") .. "/core"

-- A small copy of Random: the same seed gives the same numbers.
local Random = {}
function Random.new(seed)
	local at = (math.floor(seed or math.random(1, 2147483647)) * 2654435761 + 1013904223) % 4294967296
	local self = {}
	local function draw(): number
		at = bit32.bxor(at, bit32.lshift(at, 13))
		at = bit32.bxor(at, bit32.rshift(at, 17))
		at = bit32.bxor(at, bit32.lshift(at, 5))
		return at / 4294967296
	end
	if at == 0 then
		at = 1
	end
	function self:NextNumber(low, high)
		return (low or 0) + draw() * ((high or 1) - (low or 0))
	end
	function self:NextInteger(low, high)
		return low + math.floor(draw() * (high - low + 1))
	end
	function self:Shuffle(list)
		for i = #list, 2, -1 do
			local k = self:NextInteger(1, i)
			list[i], list[k] = list[k], list[i]
		end
	end
	function self:Clone()
		return Random.new(at)
	end
	return self
end

local compiled = {}
local function compile(path: string, patch: { string }?): string
	local key = path .. (if patch then "\0" .. patch[1] .. "\0" .. patch[2] else "")
	if not compiled[key] then
		local source = fs.readFile(path)
		if patch then
			local at, to = string.find(source, patch[1], 1, true)
			if not at then
				error(`the planted mistake does not fit any more: "{patch[1]}" is not in {path}`, 0)
			end
			source = string.sub(source, 1, at - 1) .. patch[2] .. string.sub(source, to + 1)
		end
		compiled[key] = luau.compile(source, { optimizationLevel = 1, debugLevel = 1 })
	end
	return compiled[key]
end

-- A device sees the objects of the server through a glass: same things, but it is the side of the player.
local function device(server, player)
	local self = { dead = false, player = player, incoming = {}, loaded = {}, output = server.output }
	self.problem = function(text)
		server.say("error", `on the device of {player.Name}: {text}`)
	end
	self.task = server.clock:library(self)
	self.server, self.clock, self.deferred = server, server.clock, server.deferred
	local glass, behind = {}, setmetatable({}, { __mode = "k" })
	local see
	local function unsee(value)
		if behind[value] then
			return behind[value]
		elseif type(value) == "table" and Things.kind(value) == "table" then
			local copy = {}
			for key, member in value do
				copy[unsee(key)] = unsee(member)
			end
			return copy
		end
		return value
	end
	local function seeAll(...)
		local list = table.pack(...)
		for index = 1, list.n do
			list[index] = see(list[index])
		end
		return table.unpack(list, 1, list.n)
	end
	local function unseeAll(...)
		local list = table.pack(...)
		for index = 1, list.n do
			list[index] = unsee(list[index])
		end
		return table.unpack(list, 1, list.n)
	end
	function see(value)
		local kind = Things.kind(value)
		if kind == "RBXScriptSignal" then
			local copy = setmetatable({}, { kind = "RBXScriptSignal" })
			function copy:Connect(call)
				return value:Connect(function(...)
					call(seeAll(...))
				end, self.owner)
			end
			copy.owner = self
			function copy:Once(call)
				return value:Once(function(...)
					call(seeAll(...))
				end, self.owner)
			end
			return copy
		elseif kind == "table" then
			local copy = {}
			for key, member in value do
				copy[see(key)] = see(member)
			end
			return copy
		elseif kind ~= "Instance" then
			return value
		elseif glass[value] then
			return glass[value]
		end
		local class = state[value].class
		local pane = setmetatable({}, {
			kind = "Instance",
			__tostring = function()
				return value.Name
			end,
			__index = function(_, name)
				if name == "OnClientEvent" then
					self.incoming[value] = self.incoming[value] or Things.signal(self)
					return self.incoming[value]
				elseif name == "FireServer" then
					return function(_, ...)
						local args = table.pack(unseeAll(...))
						server.task.delay(server.world.latency, function()
							server:hear(player, value.Name, table.unpack(args, 1, args.n))
						end)
					end
				elseif name == "InvokeServer" then
					return function(_, ...)
						local args = table.pack(unseeAll(...))
						local asking, answer = coroutine.running(), nil
						server.task.delay(server.world.latency, function()
							answer = table.pack(value.OnServerInvoke(player, table.unpack(args, 1, args.n)))
							self.task.delay(server.world.latency, asking)
						end)
						coroutine.yield()
						return seeAll(table.unpack(answer, 1, answer.n))
					end
				elseif class == "RunService" and (name == "IsServer" or name == "IsClient") then
					return function()
						return name == "IsClient"
					end
				elseif class == "Players" and name == "LocalPlayer" then
					return see(player)
				elseif class == "DataModel" and name == "GetService" then
					return function(_, service)
						return see(server:service(service))
					end
				end
				local inner = value[name]
				if type(inner) == "function" then
					return function(_, ...)
						return seeAll(inner(value, unseeAll(...)))
					end
				end
				return see(inner)
			end,
			__newindex = function(_, name, new)
				value[name] = unsee(new)
			end,
		})
		glass[value], behind[pane] = pane, value
		return pane
	end
	self.see, self.unsee, self.seeAll = see, unsee, seeAll
	function self:receive(remote, ...)
		self.incoming[remote] = self.incoming[remote] or Things.signal(self)
		self.incoming[remote]:keep(self.seeAll(...))
	end
	return self
end

local Server = {}
Server.__index = Server

-- The globals of a script. `side` is a server or a device.
local function globals(server, side)
	local isDevice = side ~= server
	local tree = if isDevice then side.see(server.game) else server.game
	local env = {
		game = tree,
		task = side.task,
		typeof = Things.kind,
		type = function(value)
			local kind = type(value)
			return if kind == "table" and Things.kind(value) ~= "table" then "userdata" else kind
		end,
		Vector3 = Vector3,
		CFrame = CFrame,
		Enum = Enum,
		Random = Random,
		RaycastParams = { new = function() return { FilterDescendantsInstances = {}, FilterType = Enum.RaycastFilterType.Exclude, RespectCanCollide = false, IgnoreWater = false } end },
		OverlapParams = { new = function() return { FilterDescendantsInstances = {}, FilterType = Enum.RaycastFilterType.Exclude, MaxParts = 0 } end },
		os = {
			clock = function()
				return server.clock.now + server.started
			end,
			time = function(date)
				return if date then os.time(date) else math.floor(server.world.epoch + server.clock.now)
			end,
			date = function(format, at)
				return os.date(format, at or math.floor(server.world.epoch + server.clock.now))
			end,
		},
		print = function(...)
			server.say("print", ...)
		end,
		warn = function(...)
			server.say("warn", ...)
		end,
	}
	for _, name in { "Color3", "UDim2", "UDim", "Vector2", "NumberRange", "NumberSequence", "ColorSequence", "BrickColor", "Region3", "PhysicalProperties", "Font", "Ray" } do
		env[name] = roblox[name]
	end
	env.workspace = env.game:GetService("Workspace")
	env.Instance = { new = function(class, parent)
		local made = Things.new(server, class)
		made.Parent = parent
		return if isDevice then side.see(made) else made
	end }
	return env
end

local function loader(server, side)
	local base = nil
	local loaded = {}
	local function find(path: string, from: string): string
		local parts = {}
		if string.sub(path, 1, 6) == "@game/" then
			path = string.sub(path, 7)
			for _, root in server.roots do
				if fs.isFile(`{root}/{path}.luau`) then
					return `{root}/{path}.luau`
				end
			end
			error(`there is no module {path}`, 0)
		end
		for word in string.gmatch(string.match(from, "^(.*)/") .. "/" .. path, "[^/]+") do
			if word == ".." then
				table.remove(parts)
			elseif word ~= "." then
				table.insert(parts, word)
			end
		end
		return (if string.sub(from, 1, 1) == "/" then "/" else "") .. table.concat(parts, "/") .. ".luau"
	end
	local function load(path: string, from: string)
		if Things.kind(path) == "Instance" and state[path].module then
			return state[path].module() -- a ModuleScript made by a test: state(script).module = function() return { ... } end
		elseif type(path) ~= "string" then
			error("the lab loads modules by text only", 0)
		end
		local file = find(path, from)
		if loaded[file] == nil then
			loaded[file] = "loading"
			base = base or globals(server, side)
			local env = table.clone(base)
			local name = string.match(file, "([^/]+)%.luau$")
			env.script = { Name = name, Parent = nil }
			env.require = function(other)
				return load(other, file)
			end
			local chunk = luau.load(compile(file, server.world.patches[name]), { debugName = name, environment = env })
			loaded[file] = { value = chunk() }
		elseif loaded[file] == "loading" then
			error(`{path} loads itself in a circle`, 0)
		end
		return loaded[file].value
	end
	return function(path: string)
		return load(path, server.roots[1] .. "/x")
	end, load
end

function Server:service(name)
	if not self.services[name] then
		local made = Things.new(self, name)
		self.services[name] = made
		made.Parent = self.game
	end
	return self.services[name]
end

-- A player arrives. options: policy, ping, passes, buys (says yes to every purchase window), ranks, presence, place,
-- alive = false.
function Server:join(id: number, name: string?, options)
	local settings = options or {}
	local player = Things.new(self, "Player")
	player.Name = name or `Player{id}`
	player.DisplayName = settings.display or player.Name
	player.UserId = id
	player.Presence = Enum.PlayerPresence[settings.presence or "Connected"]
	local mine = state[player]
	mine.policy, mine.ping, mine.buys, mine.ranks = settings.policy, settings.ping, settings.buys, settings.ranks
	mine.joined = true
	self.world.names[id] = player.Name
	for _, pass in settings.passes or {} do
		self.world.passes[id .. "/" .. pass] = true
	end
	player.Parent = self:service("Players")
	self:service("Players").PlayerAdded:Fire(player)
	if settings.alive ~= false then
		self:appear(player, settings.place)
	end
	for _, receipt in table.clone(self.world.receipts) do -- what was never answered with yes comes again
		if receipt.PlayerId == id then
			self.task.delay(1, function()
				self:hand(receipt)
			end)
		end
	end
	return player
end

-- A figure of three parts for the player.
function Server:appear(player, place)
	local model = Things.new(self, "Model")
	model.Name = player.Name
	for name, size in { HumanoidRootPart = Vector3.new(2, 2, 1), Head = Vector3.new(1.2, 1.2, 1.2), Torso = Vector3.new(2, 2, 1) } do
		local part = Things.new(self, "Part")
		part.Name, part.Size, part.Parent = name, size, model
		part.CFrame = CFrame.new((place or Vector3.new(0, 3, 0)) + (if name == "Head" then Vector3.new(0, 1.6, 0) else Vector3.new()))
	end
	model.PrimaryPart = model:FindFirstChild("HumanoidRootPart")
	local humanoid = Things.new(self, "Humanoid")
	humanoid.MaxHealth, humanoid.Health, humanoid.Parent = 100, 100, model
	local old = player.Character
	model.Parent = self:service("Workspace")
	player.Character = model
	if old then
		old:Destroy()
	end
	Things.fire(player, "CharacterAdded", model)
	return model
end

function Server:leave(player)
	if state[player].joined then
		state[player].joined = false
		self:service("Players").PlayerRemoving:Fire(player)
		if self.deferred then
			player.Parent = nil
			self.clock:settle()
		else
			player.Parent = nil
		end
		if self.devices[player] then
			self.devices[player].dead = true
		end
		if player.Character then
			player.Character:Destroy()
		end
	end
end

-- A message from the device of a player, as honest or as forged as you like.
function Server:hear(player, name, ...)
	for _, folder in self:service("ReplicatedStorage"):GetChildren() do
		local remote = if folder.ClassName == "Folder" then folder:FindFirstChild(name) else nil
		if remote then
			if remote.ClassName == "RemoteFunction" then
				return remote.OnServerInvoke(player, ...)
			elseif remote.ClassName == "UnreliableRemoteEvent" then
				remote.OnServerEvent:Fire(player, ...)
			else
				remote.OnServerEvent:keep(player, ...)
			end
			return nil
		end
	end
	error(`there is no message {name}`, 2)
end

-- Somebody writes into the chat; only commands listen.
function Server:type(player, text)
	for _, command in self:service("TextChatService"):GetChildren() do
		if command.ClassName == "TextChatCommand" and string.split(text, " ")[1] == command.PrimaryAlias then
			command.Triggered:Fire({ UserId = player.UserId }, text)
		end
	end
end

-- Everything this player got under this name, as lists of values.
function Server:got(player, name)
	local list = {}
	for _, message in self.sent do
		if message.player == player and message.name == name then
			table.insert(list, message.args)
		end
	end
	return list
end

-- The device of a player, with its own modules: device.require("@game/ReplicatedStorage/Kit/Client/MyData").
function Server:device(player)
	local made = device(self, player)
	self.devices[player] = made
	made.require = loader(self, made)
	return made
end

-- Robux were paid: a receipt comes, again and again until the server says "processed".
function Server:pay(player, product, id: string?)
	self.world.paid += 1
	local receipt = { PurchaseId = id or `receipt-{self.world.paid}`, PlayerId = player.UserId, ProductId = product, CurrencySpent = 25, CurrencyType = Enum.CurrencyType.Robux, PlaceIdWherePurchased = 1 }
	table.insert(self.world.receipts, receipt)
	self:hand(receipt)
	return receipt
end
function Server:hand(receipt)
	local handler = self.handlers[receipt.ProductId] or self.handlers.all
	if not handler then
		return
	end
	self.task.spawn(function()
		local answer = handler(table.clone(receipt))
		table.insert(self.world.answers, { id = receipt.PurchaseId, yes = answer == Enum.ReceiptDecision.Processed })
		if answer == Enum.ReceiptDecision.Processed then
			local at = table.find(self.world.receipts, receipt)
			if at then
				table.remove(self.world.receipts, at)
			end
		end
	end)
end

function Server:die()
	self.dead = true
	for _, one in self.devices do
		one.dead = true
	end
end

-- An orderly end: everybody leaves, BindToClose has 30 seconds.
function Server:close()
	for _, player in self:service("Players"):GetPlayers() do
		self:leave(player)
	end
	local open = #self.closers
	for _, call in self.closers do
		self.task.spawn(function()
			call()
			open -= 1
		end)
	end
	local stop = self.clock.now + 30
	while open > 0 and self.clock.now < stop do
		self.clock:step()
	end
	self.closed = open == 0
	self:die()
end

-- Runs a function that may wait, and gives back what it returned.
function Server:go(call, longest)
	return self.clock:go(self, longest or 120, call)
end

-- Errors and warnings so far, joined.
function Server:loud(kind): string
	local words = {}
	for _, line in self.output do
		if line.kind == (kind or line.kind) and line.kind ~= "print" then
			table.insert(words, line.text)
		end
	end
	return table.concat(words, "\n")
end

local World = {}
World.__index = World

function Lab.world(options)
	local settings = options or {}
	local world = setmetatable({
		clock = Clock.new(settings.frame),
		epoch = settings.epoch or 1798000000,
		cloud = {}, users = {}, topics = {}, receipts = {}, answers = {}, passes = {}, statistics = {}, badges = {}, names = {},
		requests = 0, writes = 0, guids = 0, paid = 0,
		delay = settings.delay or 0.08, -- seconds of one web request
		latency = settings.latency or 0.05, -- seconds from a device to the server
		patches = settings.patches or Lab.patches or {},
		servers = {},
	}, World)
	return world
end

function World:server(options)
	local settings = options or {}
	local server = setmetatable({
		world = self, clock = self.clock, dead = false, studio = settings.studio == true, deferred = settings.deferred ~= false,
		services = {}, tagged = {}, tagSignals = {}, output = {}, sent = {}, handlers = {}, prompts = {}, devices = {}, closers = {},
		requests = 0, nameRequests = 0, filtered = 0, started = 100 + #self.servers * 1000,
		roots = settings.roots or { Lab.core },
	}, Server)
	function server.say(kind, ...)
		local words = {}
		for index = 1, select("#", ...) do
			table.insert(words, tostring((select(index, ...))))
		end
		table.insert(server.output, { kind = kind, text = table.concat(words, " "), at = self.clock.now })
		if Lab.noisy and kind ~= "print" or Lab.noisy == "all" then
			print(`      [{kind}] {string.format("%.2f", self.clock.now)} {table.concat(words, " ")}`)
		end
	end
	server.problem = function(text)
		server.say("error", text)
	end
	server.task = self.clock:library(server)
	server.game = Things.new(server, "DataModel")
	local game = state[server.game].props
	game.Name, game.PlaceId, game.GameId, game.JobId, game.CreatorId, game.CreatorType = "Game", 1, 7, `job-{#self.servers + 1}`, 1000, Enum.CreatorType.User
	state[server.game].extra = true
	server.require = loader(server, server)
	local run = server:service("RunService")
	table.insert(self.clock.beats, function(step)
		if not server.dead then
			Services.walk(server, step)
			for _, name in { "PreSimulation", "PostSimulation", "Heartbeat", "PreRender" } do
				Things.fire(run, name, step)
			end
		end
	end)
	table.insert(self.servers, server)
	return server
end

function World:run(seconds)
	self.clock:run(seconds)
end

-- The save of a player as the store holds it now. `name` is the name of the store.
function World:saved(id, name)
	local entry = (self.cloud[name or "Players"] or {})[`User_{id}`]
	return entry and entry.Data
end

-- Suites: a body with checks, and planted mistakes that the checks must find.
--	Lab.suite("net", function(check) check("a good message arrives", got == 1) end, { { "what is broken", "Net", "old text", "new text" } })
-- Words behind the file name: quick (without the planted mistakes), list (every check), noisy (warnings and errors of the servers).
function Lab.suite(title: string, body: (check: (what: string, ok: any) -> (), planted: { string }?) -> (), plants)
	local quick = table.find(process.args, "quick") ~= nil
	Lab.noisy = table.find(process.args, "noisy") ~= nil
	Lab.telling = table.find(process.args, "list") ~= nil
	-- With a planted mistake the first failed check is enough. The body gets the mistake as its second value, so it can make
	-- long loops shorter or leave out what this mistake cannot touch.
	local function run(planted: any): (number, { string })
		local passed, failed, last = 0, {}, os.clock()
		local ok, problem = xpcall(body, function(text)
			return tostring(text) .. (if planted then "" else "\n" .. debug.traceback())
		end, function(what, good)
			if good then
				passed += 1
				if Lab.telling and not planted then
					print(string.format("  ok %5.2f s  %s", os.clock() - last, what))
					last = os.clock()
				end
			else
				table.insert(failed, what)
				if planted then
					error("found", 0)
				end
			end
		end, planted)
		if not ok and not (planted and #failed > 0) then
			table.insert(failed, `the test broke: {problem}`)
		end
		return passed, failed
	end
	local begun = os.clock()
	Lab.patches = {}
	local passed, failed = run(nil)
	for _, what in failed do
		print(`  FAILED {what}`)
	end
	local found, missed = 0, 0
	if #failed == 0 and not quick then
		Lab.noisy = false
		for _, plant in plants or {} do
			Lab.patches = { [plant[2]] = { plant[3], plant[4] } }
			local _, seen = run(plant)
			if #seen > 0 and not string.find(seen[1], "does not fit any more", 1, true) then
				found += 1
			else
				missed += 1
				print(`  NOT FOUND: {plant[1]}{if seen[1] then " (" .. seen[1] .. ")" else ""}`)
			end
		end
	end
	print(string.format("%-12s %d passed, %d failed%s   %.1f s", title, passed, #failed, if plants and not quick and #failed == 0 then `, {found} of {#plants} planted mistakes found` else "", os.clock() - begun))
	process.exit(if #failed == 0 and missed == 0 then 0 else 1)
end

return Lab

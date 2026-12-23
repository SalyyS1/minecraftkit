--!nonstrict
-- The services of the test lab: players, data stores that can fail, messages between servers, receipts, policy, statistics.
-- Everything is as strict as the engine where a mistake would cost something: a data store refuses what it cannot keep.
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local Things = require("./things")
local Vector3, CFrame, Enum = roblox.Vector3, roblox.CFrame, roblox.Enum
local state, methods, getters = Things.state, Things.methods, Things.getters

local Services = {}

-- What arrives after a value went through a data store: a copy, without the parts that get lost on the way.
local function keep(value, depth)
	local kind = type(value)
	if kind == "table" and Things.kind(value) == "table" then
		if (depth or 0) > 100 then
			error("104: Cannot store a table that contains itself", 0)
		end
		local count, texts = 0, 0
		for key in value do
			count += 1
			if type(key) == "string" then
				texts += 1
			elseif type(key) ~= "number" then
				error(`104: Cannot store keys of the type {type(key)} in data store`, 0)
			end
		end
		local copy = {}
		if texts == count then
			for key, member in value do
				copy[keep(key)] = keep(member, (depth or 0) + 1)
			end
		else
			if texts == 0 and #value ~= count then
				error("104: Cannot store a list with gaps in data store", 0)
			end
			for index = 1, #value do -- a mixed table silently loses its named members
				copy[index] = keep(value[index], (depth or 0) + 1)
			end
		end
		return copy
	elseif kind == "string" then
		if not utf8.len(value) then
			error("103: Cannot store a text with broken UTF-8 in data store", 0)
		end
		return value
	elseif kind == "number" then
		if value ~= value or math.abs(value) == math.huge then
			error("104: Cannot store a number that is not finite in data store", 0)
		end
		return value
	elseif kind == "boolean" or kind == "nil" or kind == "buffer" then
		return value
	end
	error(`104: Cannot store {typeof(value)} in data store`, 0)
end
Services.keep = keep

local function request(server, store, key, what)
	if server.dead then
		coroutine.yield()
	end
	local world = server.world
	world.requests += 1
	server.requests += 1
	local plan = world.fault and world.fault({ server = server, store = store, key = key, what = what, count = world.requests })
	server.task.wait(world.delay)
	if plan == "dies before" then
		server.dead = true
		coroutine.yield()
	elseif plan == "fails" then
		error("502: API Services rejected request with error. HTTP 502", 0)
	end
	return function() -- after the request reached the store
		if plan == "dies after" then
			server.dead = true
			coroutine.yield()
		elseif plan == "stored, says failed" then
			error("504: Request timed out", 0)
		end
	end
end

local function dataStore(server, name)
	local world = server.world
	if type(name) ~= "string" or #name < 1 or #name > 50 then
		error("The name of a data store has 1 to 50 characters", 2)
	end
	local cloud = world.cloud
	cloud[name] = cloud[name] or {}
	local function checkKey(key)
		if type(key) ~= "string" or #key < 1 or #key > 50 then
			error("102: The key of a data store has 1 to 50 characters", 0)
		end
	end
	local info = { GetMetadata = function() return {} end, GetUserIds = function() return {} end, Version = "1" }
	local store = {}
	function store:UpdateAsync(key, change)
		checkKey(key)
		local finish = request(server, name, key, "update")
		if world.twice then -- another server was faster: Roblox calls the function again
			change(keep(cloud[name][key]), info)
		end
		local value, users = change(keep(cloud[name][key]), info)
		if value == nil then
			finish()
			return nil
		end
		cloud[name][key] = keep(value)
		world.users[name .. "/" .. key] = users
		world.writes += 1
		finish()
		return keep(value), info
	end
	function store:GetAsync(key)
		checkKey(key)
		request(server, name, key, "get")()
		return keep(cloud[name][key]), info
	end
	function store:SetAsync(key, value)
		checkKey(key)
		local finish = request(server, name, key, "set")
		cloud[name][key] = keep(value)
		world.writes += 1
		finish()
		return "1"
	end
	function store:RemoveAsync(key)
		checkKey(key)
		local finish = request(server, name, key, "remove")
		local old = cloud[name][key]
		cloud[name][key] = nil
		finish()
		return old, info
	end
	return store
end

local function orderedStore(server, name)
	local store = dataStore(server, name)
	local world = server.world
	local set, update = store.SetAsync, store.UpdateAsync
	local function whole(value)
		if type(value) ~= "number" or value % 1 ~= 0 then
			error("An ordered data store keeps whole numbers only", 0)
		end
		return value
	end
	function store:SetAsync(key, value)
		return set(self, key, whole(value))
	end
	function store:UpdateAsync(key, change)
		return update(self, key, function(old)
			local new = change(old)
			return if new == nil then nil else whole(new)
		end)
	end
	function store:GetSortedAsync(ascending, size, low, high)
		if type(size) ~= "number" or size < 1 or size > 100 then
			error("PageSize must be 1 to 100", 2)
		end
		request(server, name, "", "sorted")()
		local list = {}
		for key, value in world.cloud[name] do
			if (not low or value >= low) and (not high or value <= high) then
				table.insert(list, { key = key, value = value })
			end
		end
		table.sort(list, function(a, b)
			if a.value == b.value then
				return a.key < b.key
			end
			return if ascending then a.value < b.value else a.value > b.value
		end)
		local at = 0
		local pages = { IsFinished = #list <= size }
		function pages:GetCurrentPage()
			return table.move(list, at + 1, math.min(#list, at + size), 1, {})
		end
		function pages:AdvanceToNextPageAsync()
			request(server, name, "", "sorted")()
			at += size
			self.IsFinished = at + size >= #list
		end
		return pages
	end
	return store
end

methods.DataStoreService = {
	GetDataStore = function(self, name)
		return dataStore(state[self].server, name)
	end,
	GetOrderedDataStore = function(self, name)
		return orderedStore(state[self].server, name)
	end,
}
methods.DataStoreOptions = { SetExperimentalFeatures = function() end }

methods.MessagingService = {
	SubscribeAsync = function(self, topic, call)
		local server = state[self].server
		server.task.wait(server.world.delay)
		local entry = { server = server, call = call }
		local list = server.world.topics[topic] or {}
		server.world.topics[topic] = list
		list[entry] = true
		return { Disconnect = function() list[entry] = nil end }
	end,
	PublishAsync = function(self, topic, data)
		local server = state[self].server
		server.task.wait(server.world.delay)
		if server.world.silent then
			return -- delivery is never guaranteed
		end
		for entry in server.world.topics[topic] or {} do
			entry.server.task.delay(0.2, function()
				entry.call({ Data = keep(data), Sent = server.world.epoch })
			end)
		end
	end,
}

methods.HttpService = {
	GenerateGUID = function(self, braces)
		local world = state[self].server.world
		world.guids += 1
		local text = string.format("%08x-%04x-4%03x-a%03x-%04x%08x", world.guids, math.random(0, 65535), math.random(0, 4095), math.random(0, 4095), math.random(0, 65535), math.random(0, 2147483647))
		return if braces == false then text else `\{{text}\}`
	end,
	JSONEncode = function(_, value)
		return serde.encode("json", value)
	end,
	JSONDecode = function(_, text)
		return serde.decode("json", text)
	end,
}

methods.RunService = {
	IsServer = function()
		return true
	end,
	IsClient = function()
		return false
	end,
	IsStudio = function(self)
		return state[self].server.studio
	end,
	IsRunning = function()
		return true
	end,
}

methods.Workspace = {
	GetServerTimeNow = function(self)
		local server = state[self].server
		return server.world.epoch + server.clock.now
	end,
	-- Boxes only: every part is a box in its own direction. Enough for walls, floors and enemies.
	Raycast = function(self, origin, direction, params)
		local best, length = nil, direction.Magnitude
		if length == 0 or length ~= length then
			return nil
		end
		local listed, only = {}, params ~= nil and params.FilterType == Enum.RaycastFilterType.Include
		for _, object in if params then params.FilterDescendantsInstances or {} else {} do
			listed[object] = true
		end
		for _, entry in Services.parts(self) do
			local part, inside = entry.part, false
			for _, above in entry.above do
				inside = inside or listed[above] == true
			end
			if inside == only and part.CanQuery ~= false and not (params and params.RespectCanCollide and part.CanCollide == false) then
				local at = Services.hitBox(part.CFrame:PointToObjectSpace(origin), part.CFrame:VectorToObjectSpace(direction), part.Size / 2)
				if at and (not best or at < best.at) then
					best = { at = at, part = part }
				end
			end
		end
		return if best then { Instance = best.part, Position = origin + direction * best.at, Distance = length * best.at, Normal = Vector3.new(0, 1, 0), Material = Enum.Material.Plastic } else nil
	end,
	BulkMoveTo = function(_, parts, places)
		if #parts ~= #places then
			error("Invalid lengths of part and CFrame lists", 2)
		end
		for index, part in parts do
			part.CFrame = places[index]
		end
	end,
	GetPartBoundsInBox = function(self, box, size, params)
		local list = {}
		for _, part in self:GetDescendants() do
			if part:IsA("BasePart") and Services.allowed(part, params) then
				local at = box:PointToObjectSpace(part.Position)
				local reach = part.Size.Magnitude / 2 * 0.6
				if math.abs(at.X) <= size.X / 2 + reach and math.abs(at.Y) <= size.Y / 2 + reach and math.abs(at.Z) <= size.Z / 2 + reach then
					table.insert(list, part)
				end
			end
		end
		return list
	end,
	GetPartBoundsInRadius = function(self, place, radius, params)
		local list = {}
		for _, part in self:GetDescendants() do
			if part:IsA("BasePart") and Services.allowed(part, params) and (part.Position - place).Magnitude <= radius + part.Size.Magnitude / 2 * 0.6 then
				table.insert(list, part)
			end
		end
		return list
	end,
}
-- All parts of the world with everything above them, kept until something moves in the tree.
function Services.parts(world)
	local server = state[world].server
	if not server.parts or server.parts.changes ~= server.changes then
		local list = {}
		for _, part in world:GetDescendants() do
			if part:IsA("BasePart") then
				local above, at = {}, part
				while at and at ~= world do
					table.insert(above, at)
					at = state[at].parent
				end
				table.insert(list, { part = part, above = above })
			end
		end
		server.parts = { changes = server.changes, list = list }
	end
	return server.parts.list
end
function Services.allowed(part, params): boolean
	if not params or not params.FilterDescendantsInstances then
		return true
	end
	local listed = false
	for _, object in params.FilterDescendantsInstances do
		if part == object or part:IsDescendantOf(object) then
			listed = true
		end
	end
	return listed == (params.FilterType == Enum.RaycastFilterType.Include)
end
function Services.hitBox(from, along, half): number?
	local near, far = 0, 1
	for _, axis in { "X", "Y", "Z" } do
		local o, d, h = from[axis], along[axis], half[axis]
		if math.abs(d) < 1e-9 then
			if math.abs(o) > h then
				return nil
			end
		else
			local a, b = (-h - o) / d, (h - o) / d
			near, far = math.max(near, math.min(a, b)), math.min(far, math.max(a, b))
			if near > far then
				return nil
			end
		end
	end
	return if near > 0 then near else nil
end

-- Players
methods.Players = {
	GetPlayers = function(self)
		local list = {}
		for _, child in state[self].children do
			if state[child].class == "Player" then
				table.insert(list, child)
			end
		end
		return list
	end,
	GetPlayerByUserId = function(self, id)
		for _, player in self:GetPlayers() do
			if player.UserId == id then
				return player
			end
		end
		return nil
	end,
	GetPlayerFromCharacter = function(self, character)
		for _, player in self:GetPlayers() do
			if character and player.Character == character then
				return player
			end
		end
		return nil
	end,
	GetNameFromUserIdAsync = function(self, id)
		local server = state[self].server
		server.nameRequests += 1
		server.task.wait(server.world.delay)
		return server.world.names[id] or error("User not found", 0)
	end,
}
methods.Player = {
	Kick = function(self, why)
		local server = state[self].server
		state[self].kicked = why or ""
		server:leave(self)
	end,
	GetNetworkPing = function(self)
		return state[self].ping or 0.05
	end,
	GetRankInGroupAsync = function(self, group)
		state[self].server.task.wait(0.05)
		return (state[self].ranks or {})[group] or 0
	end,
	IsVerified = function(self)
		return state[self].verified == true
	end,
	LoadCharacterAsync = function(self)
		state[self].server:appear(self)
	end,
	RequestStreamAroundAsync = function(self)
		state[self].server.task.wait(0.05)
	end,
}
getters.Player = {
	Character = function(_, mine)
		return mine.props.Character
	end,
}

-- Money, policy, statistics
methods.MarketplaceService = {
	BindReceiptHandler = function(self, kind, handler, filter)
		local server = state[self].server
		if kind ~= Enum.ReceiptType.DeveloperProduct then
			return { Disconnect = function() end }
		end
		for _, id in filter or { "all" } do
			if server.handlers[id] then
				error("A handler is already registered for this product", 2)
			end
			server.handlers[id] = handler
		end
		return { Disconnect = function()
			for _, id in filter or { "all" } do
				server.handlers[id] = nil
			end
		end }
	end,
	PromptProductPurchase = function(self, player, id)
		local server = state[self].server
		table.insert(server.prompts, { player = player, product = id })
		if state[player].buys then
			server.task.delay(0.5, function()
				server:pay(player, id)
			end)
		end
	end,
	PromptGamePassPurchase = function(self, player, id)
		local server = state[self].server
		table.insert(server.prompts, { player = player, pass = id })
		server.task.delay(0.5, function()
			local yes = state[player].buys == true
			if yes then
				server.world.passes[player.UserId .. "/" .. id] = true
			end
			self.PromptGamePassPurchaseFinished:Fire(player, id, yes)
		end)
	end,
	UserOwnsGamePassAsync = function(self, user, id)
		local server = state[self].server
		server.task.wait(server.world.delay)
		if server.world.shopDown then
			error("HTTP 500 (Internal Server Error)", 0)
		end
		return server.world.passes[user .. "/" .. id] == true
	end,
	GetProductInfoAsync = function(self, id)
		state[self].server.task.wait(0.1)
		return { PriceInRobux = 25, Name = `Product {id}` }
	end,
}
methods.PolicyService = {
	GetPolicyInfoForPlayerAsync = function(self, player)
		local server = state[self].server
		server.task.wait(server.world.delay)
		local policy = state[player].policy
		if policy == "fails" then
			error("HTTP 500 (Internal Server Error)", 0)
		end
		local answer = { ArePaidRandomItemsRestricted = false, IsPaidItemTradingAllowed = true, AreAdsAllowed = true, IsContentSharingAllowed = true, IsSubjectToChinaPolicies = false, IsEligibleToPurchaseSubscription = true, AllowedExternalLinkReferences = {} }
		for name, value in policy or {} do
			answer[name] = value
		end
		return answer
	end,
}
local function logger(name)
	return function(self, player, ...)
		if Things.kind(player) ~= "Instance" then
			error("Argument 1 missing or nil", 2)
		end
		table.insert(state[self].server.world.statistics, { name = name, player = player.Name, values = { ... } })
	end
end
methods.AnalyticsService = {
	LogOnboardingFunnelStepEvent = logger("onboarding"),
	LogFunnelStepEvent = logger("funnel"),
	LogEconomyEvent = logger("economy"),
	LogCustomEvent = logger("custom"),
	LogProgressionEvent = logger("progression"),
}
methods.BadgeService = {
	AwardBadgeAsync = function(self, user, badge)
		local server = state[self].server
		server.task.wait(server.world.delay)
		if server.world.badgesDown then
			error("HTTP 500", 0)
		end
		table.insert(server.world.badges, { user = user, badge = badge })
		return true
	end,
	UserHasBadgeAsync = function(self, user, badge)
		local server = state[self].server
		server.task.wait(server.world.delay)
		for _, given in server.world.badges do
			if given.user == user and given.badge == badge then
				return true
			end
		end
		return false
	end,
}
-- Ways are straight unless a test gives server.ways = function(from, to) return { Vector3 } or nil end
methods.PathfindingService = {
	CreatePath = function(self)
		local server = state[self].server
		local path = { Status = Enum.PathStatus.NoPath, points = {} }
		function path:ComputeAsync(from, to)
			server.task.wait(0.05)
			server.pathsAsked = (server.pathsAsked or 0) + 1
			local points = if server.ways then server.ways(from, to) else { from, to }
			self.points = {}
			for _, point in points or {} do
				table.insert(self.points, { Position = point, Action = Enum.PathWaypointAction.Walk })
			end
			self.Status = if points then Enum.PathStatus.Success else Enum.PathStatus.NoPath
		end
		function path:GetWaypoints()
			return self.points
		end
		return path
	end,
}
-- Figures with a goal walk there, straight, and stop in front of a wall. The only thing here that is a little like physics.
function Services.walk(server, seconds)
	local world = server:service("Workspace")
	for _, humanoid in server.walking or {} do
		local goal, model = state[humanoid].goal, humanoid.Parent
		local root = model and model:FindFirstChild("HumanoidRootPart")
		if goal and root and humanoid.Health > 0 then
			local way = (goal - root.Position) * Vector3.new(1, 0, 1)
			local step = math.min(way.Magnitude, humanoid.WalkSpeed * seconds)
			if way.Magnitude < 0.3 then
				state[humanoid].goal = nil
			else
				local found = world:Raycast(root.Position, way.Unit * (step + 1.2), { FilterDescendantsInstances = { model }, FilterType = Enum.RaycastFilterType.Exclude, RespectCanCollide = true })
				if not found or found.Instance.Parent:FindFirstChildOfClass("Humanoid") then
					model:PivotTo(model:GetPivot() + way.Unit * step)
				end
			end
		end
	end
end
methods.TextService = {
	FilterStringAsync = function(self, text, user)
		local server = state[self].server
		server.task.wait(server.world.delay)
		server.filtered += 1
		if server.world.filterDown then
			error("The filter does not answer", 0)
		end
		local clean = string.gsub(text, "[Bb]ad", "###")
		return { GetNonChatStringForBroadcastAsync = function() return clean end, GetNonChatStringForUserAsync = function() return clean end }
	end,
}
methods.ConfigService = {
	GetConfigAsync = function(self)
		local server = state[self].server
		server.task.wait(server.world.delay)
		if not server.world.config then
			error("ConfigService: Failed to load config", 0)
		end
		local values = table.clone(server.world.config)
		local snapshot = { UpdateAvailable = Things.signal(server) }
		function snapshot:GetValue(name)
			return values[name]
		end
		function snapshot:Refresh()
			values = table.clone(server.world.config)
		end
		server.config = snapshot -- a test changes world.config and fires server.config.UpdateAvailable
		return snapshot
	end,
}
methods.GroupService = {
	GetRolesInGroupAsync = function(self, user, group)
		local server = state[self].server
		server.task.wait(server.world.delay)
		local player = server:service("Players"):GetPlayerByUserId(user)
		local rank = player and (state[player].ranks or {})[group]
		return { IsMember = rank ~= nil, Roles = if rank then { { Id = 1, Name = "Role", Rank = rank } } else {} }
	end,
}
methods.UserService = {
	GetUserInfosByUserIdsAsync = function(self, ids)
		local server = state[self].server
		server.nameRequests += 1
		server.task.wait(server.world.delay)
		local list = {}
		for _, id in ids do
			if server.world.names[id] then
				table.insert(list, { Id = id, Username = server.world.names[id], DisplayName = server.world.names[id] })
			end
		end
		return list
	end,
}
methods.Debris = {
	AddItem = function(self, object, seconds)
		state[self].server.task.delay(seconds or 10, function()
			object:Destroy()
		end)
	end,
}
methods.Teams = {
	GetTeams = function(self)
		return self:GetChildren()
	end,
}
methods.DataModel = {
	GetService = function(self, name)
		return state[self].server:service(name)
	end,
	BindToClose = function(self, call)
		table.insert(state[self].server.closers, call)
	end,
	IsLoaded = function()
		return true
	end,
}

-- Remote events and functions: what the server sends is written down, and reaches the device of a player when there is one.
local function deliver(remote, player, ...)
	local server = state[remote].server
	table.insert(server.sent, { name = remote.Name, player = player, args = table.pack(...) })
	local device = server.devices[player]
	if device then
		local args = table.pack(...)
		server.task.delay(server.world.latency, function()
			device:receive(remote, table.unpack(args, 1, args.n))
		end)
	end
end
local remoteMethods = {
	FireClient = function(self, player, ...)
		if Things.kind(player) ~= "Instance" or player.ClassName ~= "Player" then
			error("FireClient: player argument must be a Player object", 2)
		end
		deliver(self, player, ...)
	end,
	FireAllClients = function(self, ...)
		for _, player in state[self].server:service("Players"):GetPlayers() do
			deliver(self, player, ...)
		end
	end,
}
methods.RemoteEvent = remoteMethods
methods.UnreliableRemoteEvent = remoteMethods

return Services

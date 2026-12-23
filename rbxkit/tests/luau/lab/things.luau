--!nonstrict
-- The objects of the test lab: enough of Instance, signals, attributes and tags for scripts that run on a server.
-- Names are checked against the class list of Lune, so a wrong property name is an error here as in the engine.
-- It knows no physics and no pictures.
local roblox = require("@lune/roblox")
local database = roblox.getReflectionDatabase()
local Vector3, CFrame = roblox.Vector3, roblox.CFrame

local Things = {}

-- Classes and properties that are newer than the list of Lune.
local NEWER = { PlayerPresence = "Instance" }
local EXTRA = { Player = { Presence = true, User = true }, BasePart = { Position = true, AssemblyLinearVelocity = true }, MarketplaceService = { ProcessReceipt = true }, RemoteFunction = { OnServerInvoke = true, OnClientInvoke = true } }
local EVENTS = {
	Instance = { "ChildAdded", "ChildRemoved", "DescendantAdded", "AncestryChanged", "Destroying", "AttributeChanged", "Changed" },
	Players = { "PlayerAdded", "PlayerRemoving" },
	Player = { "CharacterAdded", "CharacterRemoving", "Chatted" },
	BasePart = { "Touched", "TouchEnded" },
	Humanoid = { "Died", "MoveToFinished", "HealthChanged", "StateChanged" },
	RunService = { "Heartbeat", "PreSimulation", "PostSimulation", "Stepped", "PreRender", "RenderStepped" },
	RemoteEvent = { "OnServerEvent", "OnClientEvent" },
	UnreliableRemoteEvent = { "OnServerEvent", "OnClientEvent" },
	BindableEvent = { "Event" },
	ProximityPrompt = { "Triggered", "PromptShown", "PromptHidden" },
	ClickDetector = { "MouseClick" },
	TextChatCommand = { "Triggered" },
	MarketplaceService = { "PromptGamePassPurchaseFinished", "PromptProductPurchaseFinished" },
}

local state = setmetatable({}, { __mode = "k" })
Things.state = state

function Things.kind(value: any): string
	if type(value) == "table" then
		local mark = getmetatable(value)
		if type(mark) == "table" and rawget(mark, "kind") then
			return mark.kind
		end
	end
	return typeof(value)
end

-- Superclasses from the class itself up to Instance.
local chains = {}
local function chain(class: string): { string }
	if not chains[class] then
		local list, at = {}, class
		while at do
			table.insert(list, at)
			local entry = database:GetClass(at)
			at = if entry then entry.Superclass else NEWER[at]
		end
		if list[#list] ~= "Instance" and class ~= "Object" and list[#list] ~= "Object" then
			error(`the lab does not know the class {class}`, 0)
		end
		chains[class] = list
	end
	return chains[class]
end
Things.chain = chain

local function known(class: string, name: string): (boolean, any)
	for _, up in chain(class) do
		local entry = database:GetClass(up)
		if entry and entry.Properties[name] then
			for _, below in chain(class) do
				local lower = database:GetClass(below)
				if lower and lower.DefaultProperties[name] ~= nil then
					return true, lower.DefaultProperties[name]
				end
			end
			return true, nil
		elseif EXTRA[up] and EXTRA[up][name] then
			return true, nil
		end
	end
	return false, nil
end

local function has(list: { [string]: { string } }, class: string, name: string): boolean
	for _, up in chain(class) do
		if list[up] and table.find(list[up], name) then
			return true
		end
	end
	return false
end

-- Signals. With deferred = true (the setting of new places) a handler runs after the code that caused it.
local Connection = { kind = "RBXScriptConnection" }
Connection.__index = Connection
function Connection:Disconnect()
	self.Connected = false
	self.signal.handlers[self] = nil
	local at = table.find(self.signal.order, self)
	if at then
		table.remove(self.signal.order, at)
	end
end

local Signal = { kind = "RBXScriptSignal" }
Signal.__index = Signal
function Things.signal(server)
	return setmetatable({ server = server, handlers = {}, order = {}, waiting = nil }, Signal)
end
function Signal:Connect(call, owner)
	if type(call) ~= "function" then
		error("Attempt to connect failed: Passed value is not a function", 2)
	end
	local connection = setmetatable({ Connected = true, signal = self, call = call, owner = owner or self.server }, Connection)
	self.handlers[connection] = true
	table.insert(self.order, connection)
	if self.waiting then -- messages that came before anybody listened
		local list = self.waiting
		self.waiting = nil
		for _, args in list do
			self:Fire(table.unpack(args, 1, args.n))
		end
	end
	return connection
end
function Signal:Once(call, owner)
	local connection
	connection = self:Connect(function(...)
		connection:Disconnect()
		call(...)
	end, owner)
	return connection
end
function Signal:Wait()
	local thread = coroutine.running()
	self:Once(function(...)
		self.server.task.spawn(thread, ...)
	end)
	return coroutine.yield()
end
-- Only the lab fires engine signals.
function Signal:Fire(...)
	local clock = self.server.clock
	for _, connection in table.clone(self.order) do
		if self.server.deferred then
			clock:defer(connection.owner, function(...)
				if connection.Connected then
					connection.call(...)
				end
			end, ...)
		else
			clock:spawn(connection.owner, connection.call, ...)
		end
	end
end
function Signal:keep(...) -- like a remote event: waits for the first listener
	if #self.order > 0 then
		self:Fire(...)
	else
		self.waiting = self.waiting or {}
		if #self.waiting < 256 then
			table.insert(self.waiting, table.pack(...))
		end
	end
end

-- Objects
local methods, getters, setters = {}, {}, {}
Things.methods, Things.getters, Things.setters = methods, getters, setters

local function look(list, class: string, name: string)
	for _, up in chain(class) do
		if list[up] and list[up][name] then
			return list[up][name]
		end
	end
	return nil
end

-- What a name means for a class, looked up once: the class list of Lune is slow to ask.
local meanings = {}
local function meaning(class: string, name: string)
	local list = meanings[class]
	if not list then
		list = {}
		meanings[class] = list
	end
	local entry = list[name]
	if not entry then
		local there, default = known(class, name)
		entry = { getter = look(getters, class, name), setter = look(setters, class, name), method = look(methods, class, name), event = has(EVENTS, class, name), there = there, default = default }
		list[name] = entry
	end
	return entry
end

local Mark = { kind = "Instance" }
function Mark.__tostring(self)
	return state[self].props.Name
end
function Mark.__index(self, name)
	local mine = state[self]
	if mine.props[name] ~= nil then
		return mine.props[name]
	end
	local entry = meaning(mine.class, name)
	if entry.getter then
		return entry.getter(self, mine)
	elseif entry.method then
		return entry.method
	elseif mine.signals[name] then
		return mine.signals[name]
	elseif entry.event then
		mine.signals[name] = Things.signal(mine.server)
		return mine.signals[name]
	end
	for _, child in mine.children do
		if state[child].props.Name == name then
			return child
		end
	end
	if entry.there then
		return entry.default
	end
	error(`{name} is not a valid member of {mine.class} "{self:GetFullName()}"`, 2)
end
function Mark.__newindex(self, name, value)
	local mine = state[self]
	local entry = meaning(mine.class, name)
	if entry.setter then
		entry.setter(self, value, mine)
	elseif name == "Name" or entry.there then
		mine.props[name] = value
	else
		error(`{name} is not a valid member of {mine.class} "{self:GetFullName()}"`, 2)
	end
	local signal = mine.signals["changed " .. name]
	if signal then
		signal:Fire()
	end
end

function Things.new(server, class: string)
	chain(class)
	local self = setmetatable({}, Mark)
	state[self] = { server = server, class = class, props = { Name = class }, children = {}, attributes = {}, tags = {}, signals = {}, parent = nil }
	return self
end

local function fire(object, name, ...)
	local signal = state[object].signals[name]
	if signal then
		signal:Fire(...)
	end
end
Things.fire = fire

local function inTree(object): boolean
	local at = object
	while state[at].parent do
		at = state[at].parent
	end
	return at == state[object].server.game
end

local function tagSignal(server, tag: string, which: string)
	local key = which .. tag
	server.tagSignals[key] = server.tagSignals[key] or Things.signal(server)
	return server.tagSignals[key]
end

local function enter(object, there: boolean)
	local server = state[object].server
	for _, one in { object, table.unpack(object:GetDescendants()) } do
		for tag in state[one].tags do
			local list = server.tagged[tag] or {}
			server.tagged[tag] = list
			local at = table.find(list, one)
			if there and not at then
				table.insert(list, one)
				tagSignal(server, tag, "added "):Fire(one)
			elseif not there and at then
				table.remove(list, at)
				tagSignal(server, tag, "removed "):Fire(one)
			end
		end
	end
end

getters.Instance = {
	ClassName = function(_, mine)
		return mine.class
	end,
	Parent = function(_, mine)
		return mine.parent
	end,
}
setters.Instance = {
	Parent = function(self, parent, mine)
		if mine.locked then
			error(`The Parent property of {mine.props.Name} is locked, current parent: NULL, new parent {parent}`, 3)
		elseif parent == mine.parent then
			return
		elseif parent ~= nil and Things.kind(parent) ~= "Instance" then
			error(`invalid argument #3 (Instance expected, got {typeof(parent)})`, 3)
		end
		local was, old = inTree(self), mine.parent
		if old then
			table.remove(state[old].children, table.find(state[old].children, self))
		end
		mine.parent = parent
		if parent then
			table.insert(state[parent].children, self)
		end
		mine.server.changes = (mine.server.changes or 0) + 1 -- lists of parts that were kept are old now
		if old then
			fire(old, "ChildRemoved", self)
		end
		if parent then
			fire(parent, "ChildAdded", self)
		end
		fire(self, "AncestryChanged", self, parent)
		local is = inTree(self)
		if was ~= is then
			enter(self, is)
		end
	end,
}
methods.Instance = {
	IsA = function(self, class)
		return table.find(chain(state[self].class), class) ~= nil or class == "Instance"
	end,
	GetChildren = function(self)
		return table.clone(state[self].children)
	end,
	GetDescendants = function(self)
		local list = {}
		local function walk(object)
			for _, child in state[object].children do
				table.insert(list, child)
				walk(child)
			end
		end
		walk(self)
		return list
	end,
	FindFirstChild = function(self, name, deep)
		for _, child in if deep then self:GetDescendants() else state[self].children do
			if state[child].props.Name == name then
				return child
			end
		end
		return nil
	end,
	FindFirstChildOfClass = function(self, class)
		for _, child in state[self].children do
			if state[child].class == class then
				return child
			end
		end
		return nil
	end,
	FindFirstChildWhichIsA = function(self, class, deep)
		for _, child in if deep then self:GetDescendants() else state[self].children do
			if child:IsA(class) then
				return child
			end
		end
		return nil
	end,
	FindFirstAncestorOfClass = function(self, class)
		local at = state[self].parent
		while at and state[at].class ~= class do
			at = state[at].parent
		end
		return at
	end,
	WaitForChild = function(self, name, longest)
		local server = state[self].server
		local from = server.clock.now
		local told = false
		while true do
			local child = self:FindFirstChild(name)
			if child then
				return child
			elseif longest and server.clock.now - from >= longest then
				return nil
			elseif not longest and not told and server.clock.now - from > 5 then
				told = true
				server.say("warn", `Infinite yield possible on '{self:GetFullName()}:WaitForChild("{name}")'`)
			end
			server.task.wait()
		end
	end,
	GetFullName = function(self)
		local words, at = {}, self
		while at and at ~= state[self].server.game do
			table.insert(words, 1, state[at].props.Name)
			at = state[at].parent
		end
		return table.concat(words, ".")
	end,
	IsDescendantOf = function(self, other)
		local at = state[self].parent
		while at do
			if at == other then
				return true
			end
			at = state[at].parent
		end
		return false
	end,
	IsAncestorOf = function(self, other)
		return other:IsDescendantOf(self)
	end,
	Destroy = function(self)
		if state[self].locked then
			return -- twice does nothing, as in the engine
		end
		fire(self, "Destroying")
		for _, child in self:GetChildren() do
			child:Destroy()
		end
		self.Parent = nil
		state[self].locked = true
		for _, signal in state[self].signals do
			for _, connection in table.clone(signal.order) do
				if not connection.once then
					connection:Disconnect()
				end
			end
		end
	end,
	ClearAllChildren = function(self)
		for _, child in self:GetChildren() do
			child:Destroy()
		end
	end,
	Clone = function(self)
		local twins = {}
		local function twin(object)
			local mine = state[object]
			local copy = Things.new(mine.server, mine.class)
			state[copy].props = table.clone(mine.props)
			state[copy].attributes = table.clone(mine.attributes)
			state[copy].tags = table.clone(mine.tags)
			twins[object] = copy
			for _, child in mine.children do
				twin(child).Parent = copy
			end
			return copy
		end
		local copy = twin(self)
		for _, one in twins do -- what points to something inside points to the copy of it
			for name, value in state[one].props do
				if twins[value] then
					state[one].props[name] = twins[value]
				end
			end
		end
		return copy
	end,
	SetAttribute = function(self, name, value)
		local mine = state[self]
		if type(name) ~= "string" or not string.match(name, "^[%w_]+$") or #name > 100 then
			error(`Attribute name "{name}" is not allowed: only letters, digits and _`, 2)
		elseif type(value) == "table" and Things.kind(value) ~= "Instance" or type(value) == "function" then
			error(`{type(value)} is not a supported attribute type`, 2)
		end
		if mine.attributes[name] ~= value then
			mine.attributes[name] = value
			fire(self, "AttributeChanged", name)
			fire(self, "attribute " .. name)
		end
	end,
	GetAttribute = function(self, name)
		return state[self].attributes[name]
	end,
	GetAttributes = function(self)
		return table.clone(state[self].attributes)
	end,
	GetAttributeChangedSignal = function(self, name)
		local mine = state[self]
		mine.signals["attribute " .. name] = mine.signals["attribute " .. name] or Things.signal(mine.server)
		return mine.signals["attribute " .. name]
	end,
	GetPropertyChangedSignal = function(self, name)
		local mine = state[self]
		mine.signals["changed " .. name] = mine.signals["changed " .. name] or Things.signal(mine.server)
		return mine.signals["changed " .. name]
	end,
	AddTag = function(self, tag)
		state[self].tags[tag] = true
		if inTree(self) then
			enter(self, true)
		end
	end,
	RemoveTag = function(self, tag)
		local server = state[self].server
		state[self].tags[tag] = nil
		local list = server.tagged[tag] or {}
		local at = table.find(list, self)
		if at then
			table.remove(list, at)
			tagSignal(server, tag, "removed "):Fire(self)
		end
	end,
	HasTag = function(self, tag)
		return state[self].tags[tag] == true
	end,
	GetTags = function(self)
		local list = {}
		for tag in state[self].tags do
			table.insert(list, tag)
		end
		return list
	end,
}

-- Parts, models, figures
getters.BasePart = {
	CFrame = function(_, mine)
		return mine.props.CFrame or CFrame.new()
	end,
	Position = function(self)
		return self.CFrame.Position
	end,
	Size = function(_, mine)
		return mine.props.Size or Vector3.new(4, 1.2, 2)
	end,
}
setters.BasePart = {
	CFrame = function(_, value, mine)
		mine.props.CFrame = value
	end,
	Position = function(self, value, mine)
		mine.props.CFrame = CFrame.new(value) * (self.CFrame - self.CFrame.Position)
	end,
}
methods.BasePart = {
	GetPivot = function(self)
		return self.CFrame
	end,
	PivotTo = function(self, to)
		self.CFrame = to
	end,
	SetNetworkOwner = function(self, player)
		state[self].owner = player
	end,
	GetTouchingParts = function()
		return {}
	end,
}
local function primary(model)
	local named = state[model].props.PrimaryPart
	return named or model:FindFirstChild("HumanoidRootPart") or model:FindFirstChildWhichIsA("BasePart", true)
end
methods.Model = {
	GetPivot = function(self)
		local mine = state[self].props
		if not mine.PrimaryPart and mine.WorldPivot then
			return mine.WorldPivot
		end
		local part = primary(self)
		return if part then part.CFrame * (state[part].props.PivotOffset or CFrame.new()) else CFrame.new()
	end,
	GetBoundingBox = function(self) -- for upright parts
		local low, high = Vector3.one * 1e9, Vector3.one * -1e9
		for _, one in self:GetDescendants() do
			if one:IsA("BasePart") then
				low, high = low:Min(one.Position - one.Size / 2), high:Max(one.Position + one.Size / 2)
			end
		end
		return CFrame.new((low + high) / 2), high - low
	end,
	PivotTo = function(self, to)
		local change = to * self:GetPivot():Inverse()
		for _, one in self:GetDescendants() do
			if one:IsA("BasePart") then
				one.CFrame = change * one.CFrame
			end
		end
		if not state[self].props.PrimaryPart then
			state[self].props.WorldPivot = to
		end
	end,
	GetExtentsSize = function(self)
		local part = primary(self)
		return if part then part.Size else Vector3.new()
	end,
}
getters.Humanoid = {
	Health = function(_, mine)
		return mine.props.Health or 100
	end,
	MoveDirection = function(self, mine) -- nil in the list of Lune
		return mine.props.MoveDirection or Vector3.new()
	end,
}
setters.Humanoid = {
	Health = function(self, value, mine)
		local old = mine.props.Health or 100
		local new = math.clamp(value, 0, self.MaxHealth)
		mine.props.Health = new
		if new ~= old then
			fire(self, "HealthChanged", new)
		end
		if new <= 0 and old > 0 then
			fire(self, "Died")
		end
	end,
}
methods.Humanoid = {
	TakeDamage = function(self, amount)
		if self.Health > 0 and not self.Parent:FindFirstChildOfClass("ForceField") then
			self.Health -= amount
		end
	end,
	MoveTo = function(self, place)
		local mine = state[self]
		mine.goal = place
		mine.server.walking = mine.server.walking or {}
		if not table.find(mine.server.walking, self) then
			table.insert(mine.server.walking, self)
		end
	end,
	ChangeState = function() end,
	SetStateEnabled = function() end,
	UnequipTools = function() end,
}
methods.BindableEvent = {
	Fire = function(self, ...)
		self.Event:Fire(...)
	end,
}

-- CollectionService belongs to the tree, so it stands here.
methods.CollectionService = {
	GetTagged = function(self, tag)
		return table.clone(state[self].server.tagged[tag] or {})
	end,
	GetInstanceAddedSignal = function(self, tag)
		return tagSignal(state[self].server, tag, "added ")
	end,
	GetInstanceRemovedSignal = function(self, tag)
		return tagSignal(state[self].server, tag, "removed ")
	end,
	HasTag = function(_, object, tag)
		return object:HasTag(tag)
	end,
	AddTag = function(_, object, tag)
		object:AddTag(tag)
	end,
}

return Things

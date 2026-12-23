--!nonstrict
-- The objects of the stage: Instance.new for everything a client script makes. Names of members come from data/api/engine.json,
-- so a wrong name is an error here as in Roblox, and a value of the wrong type too. Values nobody has set come from Lune.
local fs = require("@lune/fs")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local Things = {}

local FITS = { -- a value of this type may be given where the other one is asked for
	number = { float = true, int = true, double = true, int64 = true }, boolean = { bool = true }, string = { string = true, Content = true, ContentId = true, LocalizationKey = true },
}

-- First values that are missing in the list of Lune.
local Enum = roblox.Enum
local MORE = {
	GuiObject = { AutomaticSize = Enum.AutomaticSize.None, SizeConstraint = Enum.SizeConstraint.RelativeXY },
	UIGridStyleLayout = { SortOrder = Enum.SortOrder.LayoutOrder, HorizontalAlignment = Enum.HorizontalAlignment.Left, VerticalAlignment = Enum.VerticalAlignment.Top },
	UIListLayout = { FillDirection = Enum.FillDirection.Vertical },
	UIGridLayout = { FillDirection = Enum.FillDirection.Horizontal },
	UICorner = { CornerRadius = roblox.UDim.new(0, 8) },
	UIGradient = { Offset = roblox.Vector2.new(0, 0), Type = Enum.GradientType.Linear, TileMode = Enum.GradientTileMode.Clamp },
}

function Things.open(kit: string, clock, note: (string) -> ())
	local engine = serde.decode("json", fs.readFile(kit .. "/data/api/engine.json"))
	local database = roblox.getReflectionDatabase()
	local world = { getters = {}, methods = {}, watchers = {}, changed = true }
	local state = setmetatable({}, { __mode = "k" })
	world.state = state

	---------------------------------------------------------------------------------------------- what a class has

	local known = {}
	local function class(name: string)
		if known[name] then
			return known[name]
		end
		local entry = engine.classes[name]
		if not entry then
			error(`Unable to create an Instance of type "{name}"`, 0)
		end
		local info = { name = name, members = {}, up = { [name] = true }, defaults = {} }
		if entry[1] ~= "" then
			local above = class(entry[1])
			for member, what in above.members do
				info.members[member] = what
			end
			for up in above.up do
				info.up[up] = true
			end
		end
		if entry[3] and entry[3] ~= "" then
			for _, line in string.split(entry[3], "\n") do
				local parts = string.split(line, "\t")
				info.members[parts[1]] = { kind = string.sub(parts[2], 1, 1), marks = string.sub(parts[2], 2), type = parts[3] or "" }
			end
		end
		local described = database:GetClass(name)
		if described then
			for member, value in described.DefaultProperties do
				info.defaults[member] = value
			end
		end
		for up in info.up do
			for member, value in MORE[up] or {} do
				if info.defaults[member] == nil then
					info.defaults[member] = value
				end
			end
		end
		known[name] = info
		return info
	end
	world.class = class

	function world.isA(object, name: string): boolean
		return class(state[object].class).up[name] == true
	end

	local function member(info, name: string)
		return info.members[name]
	end

	---------------------------------------------------------------------------------------------- signals

	local Connection = { __type = "RBXScriptConnection" }
	Connection.__index = Connection
	function Connection:Disconnect()
		self.Connected = false
		local at = table.find(self.signal.list, self)
		if at then
			table.remove(self.signal.list, at)
		end
	end
	local Signal = { __type = "RBXScriptSignal" }
	Signal.__index = Signal
	function world.signal()
		return setmetatable({ list = {} }, Signal)
	end
	function Signal:Connect(call)
		if type(call) ~= "function" then
			error("Attempt to connect failed: Passed value is not a function", 2)
		end
		local connection = setmetatable({ Connected = true, signal = self, call = call }, Connection)
		table.insert(self.list, connection)
		return connection
	end
	Signal.ConnectParallel = Signal.Connect
	function Signal:Once(call)
		local connection
		connection = self:Connect(function(...)
			connection:Disconnect()
			call(...)
		end)
		return connection
	end
	function Signal:Wait()
		local thread = coroutine.running()
		self:Once(function(...)
			clock:spawn(thread, ...)
		end)
		return coroutine.yield()
	end
	function Signal:Fire(...)
		for _, connection in table.clone(self.list) do
			clock:defer(function(...)
				if connection.Connected then
					connection.call(...)
				end
			end, ...)
		end
	end

	local function signalOf(object, key: string)
		local mine = state[object]
		mine.signals[key] = mine.signals[key] or world.signal()
		return mine.signals[key]
	end
	function world.fire(object, key: string, ...)
		local signal = state[object].signals[key]
		if signal then
			signal:Fire(...)
		end
	end
	local fire = world.fire
	-- A property that the stage itself has changed, for example a size.
	function world.tell(object, name: string)
		fire(object, "=" .. name)
		fire(object, "Changed", name)
	end

	---------------------------------------------------------------------------------------------- objects

	local Mark = { __type = "Instance" }
	function Mark.__tostring(self)
		return state[self].props.Name
	end
	function Mark.__index(self, name)
		local mine = state[self]
		local value = mine.props[name]
		if value ~= nil then
			return value
		end
		if name == "Parent" then
			return mine.parent
		elseif name == "ClassName" then
			return mine.class
		end
		local info = mine.info
		local what = info.members[name]
		if what then
			local getter = world.getters[name]
			if getter and what.kind == "P" then
				local got = getter(self, mine)
				if got ~= nil then
					return got
				end
			end
			if what.kind == "E" then
				return signalOf(self, name)
			elseif what.kind == "F" then
				local own = world.methods[mine.class .. "." .. name] or world.methods[name]
				if own then
					return own
				end
				return function()
					note(`{mine.class}:{name}() does nothing on this stage.`)
					return nil
				end
			elseif what.kind == "P" then
				return info.defaults[name]
			end
			return nil
		end
		for _, child in mine.kids do
			if state[child].props.Name == name then
				return child
			end
		end
		error(`{name} is not a valid member of {mine.class} "{self:GetFullName()}"`, 2)
	end

	local function check(mine, name: string, what, value)
		if value == nil then
			return
		end
		local kind, wish = typeof(value), what.type
		if kind == "table" then
			kind = if state[value] then "Instance" else "table"
		end
		local ok = kind == wish or (FITS[kind] and FITS[kind][wish]) or (kind == "Instance" and (known[wish] or engine.classes[wish]) ~= nil)
			or (kind == "EnumItem" and wish == `Enum.{string.match(tostring(value), "^Enum%.([%w_]+)%.") or tostring(value.EnumType)}`)
			or (string.sub(wish, 1, 5) == "Enum." and (kind == "string" or kind == "number")) or (wish == "string" and kind == "number") or wish == "Variant" or wish == "CoordinateFrame" and kind == "CFrame"
		if not ok then
			error(`{mine.class}.{name}: {wish} expected, got {kind}`, 3)
		end
	end

	local function leave(object)
		local mine = state[object]
		if mine.parent then
			local list = state[mine.parent].kids
			local at = table.find(list, object)
			if at then
				table.remove(list, at)
			end
			fire(mine.parent, "ChildRemoved", object)
			mine.parent = nil
		end
	end

	local function tellTree(object, parent)
		fire(object, "AncestryChanged", object, parent)
		for _, child in state[object].kids do
			tellTree(child, parent)
		end
	end

	function Mark.__newindex(self, name, value)
		local mine = state[self]
		if name == "Parent" then
			if value == mine.parent then
				return
			elseif value ~= nil and not state[value] then
				error(`invalid argument #3 (Instance expected, got {typeof(value)})`, 2)
			elseif mine.dead and value ~= nil then
				error(`The Parent property of {mine.props.Name} is locked, current parent: NULL, new parent {value}`, 2)
			end
			leave(self)
			mine.parent = value
			if value then
				table.insert(state[value].kids, self)
				fire(value, "ChildAdded", self)
			end
			world.changed = true
			tellTree(self, value)
			return
		end
		local what = member(mine.info, name)
		if not what or what.kind == "F" or what.kind == "E" then
			error(`{name} is not a valid member of {mine.class} "{self:GetFullName()}"`, 2)
		elseif what.kind == "C" then
			mine.props[name] = value
			return
		elseif string.find(what.marks, "r") then
			error(`Unable to assign property {name}. Property is read only`, 2)
		end
		check(mine, name, what, value)
		if type(value) == "number" and value ~= value then
			error(`{mine.class}.{name} was set to a number that is none (0/0)`, 2)
		end
		if mine.props[name] == value and value ~= nil then
			return
		end
		mine.props[name] = value
		world.changed = true
		world.tell(self, name)
		if world.watchers[name] then
			world.watchers[name](self, value)
		end
	end

	function world.new(name: string)
		local info = class(name)
		local self = setmetatable({}, Mark)
		state[self] = { class = name, info = info, props = { Name = name }, kids = {}, attributes = {}, tags = {}, signals = {}, parent = nil }
		return self
	end
	-- Sets what scripts may only read.
	function world.set(object, values)
		for name, value in values do
			state[object].props[name] = value
		end
		world.changed = true
	end

	---------------------------------------------------------------------------------------------- what every object can do

	local methods = world.methods
	function methods.IsA(self, name)
		return state[self].info.up[name] == true
	end
	function methods.GetChildren(self)
		return table.clone(state[self].kids)
	end
	function methods.GetDescendants(self)
		local list = {}
		local function walk(object)
			for _, child in state[object].kids do
				table.insert(list, child)
				walk(child)
			end
		end
		walk(self)
		return list
	end
	function methods.FindFirstChild(self, name, deep)
		for _, child in if deep then self:GetDescendants() else state[self].kids do
			if state[child].props.Name == name then
				return child
			end
		end
		return nil
	end
	function methods.FindFirstChildOfClass(self, name)
		for _, child in state[self].kids do
			if state[child].class == name then
				return child
			end
		end
		return nil
	end
	function methods.FindFirstChildWhichIsA(self, name, deep)
		for _, child in if deep then self:GetDescendants() else state[self].kids do
			if state[child].info.up[name] then
				return child
			end
		end
		return nil
	end
	local function above(test)
		return function(self, name)
			local at = state[self].parent
			while at do
				if test(state[at], name) then
					return at
				end
				at = state[at].parent
			end
			return nil
		end
	end
	methods.FindFirstAncestor = above(function(one, name) return one.props.Name == name end)
	methods.FindFirstAncestorOfClass = above(function(one, name) return one.class == name end)
	methods.FindFirstAncestorWhichIsA = above(function(one, name) return one.info.up[name] == true end)
	function methods.WaitForChild(self, name, patience)
		local begun = clock.now
		while true do
			local child = methods.FindFirstChild(self, name)
			if child then
				return child
			end
			if clock.now - begun > (patience or 5) then
				if not patience then
					note(`Infinite yield possible on "{self:GetFullName()}:WaitForChild("{name}")"`)
				end
				return nil
			end
			clock:sleep(0, coroutine.running())
			coroutine.yield()
		end
	end
	function methods.IsDescendantOf(self, other)
		local at = state[self].parent
		while at do
			if at == other then
				return true
			end
			at = state[at].parent
		end
		return other == nil
	end
	function methods.IsAncestorOf(self, other)
		return other ~= nil and methods.IsDescendantOf(other, self)
	end
	function methods.GetFullName(self)
		local names, at = {}, self
		while at and state[at].class ~= "DataModel" do
			table.insert(names, 1, state[at].props.Name)
			at = state[at].parent
		end
		return table.concat(names, ".")
	end
	function methods.Destroy(self)
		local mine = state[self]
		if mine.dead then
			return
		end
		fire(self, "Destroying")
		for _, signal in mine.signals do -- what was called with this very change still arrives, nothing later
			local list = signal.list
			clock:defer(function()
				for _, connection in table.clone(list) do
					connection:Disconnect()
				end
			end)
		end
		for _, child in table.clone(mine.kids) do
			methods.Destroy(child)
		end
		self.Parent = nil
		mine.dead = true
	end
	function methods.ClearAllChildren(self)
		for _, child in table.clone(state[self].kids) do
			methods.Destroy(child)
		end
	end
	function methods.Clone(self)
		local mine = state[self]
		local copy = world.new(mine.class)
		for name, value in mine.props do
			state[copy].props[name] = value
		end
		state[copy].attributes, state[copy].tags = table.clone(mine.attributes), table.clone(mine.tags)
		for _, child in mine.kids do
			methods.Clone(child).Parent = copy
		end
		return copy
	end
	function methods.GetPropertyChangedSignal(self, name)
		if not member(state[self].info, name) then
			error(`{name} is not a valid property name.`, 2)
		end
		return signalOf(self, "=" .. name)
	end
	function methods.GetAttribute(self, name)
		return state[self].attributes[name]
	end
	function methods.GetAttributes(self)
		return table.clone(state[self].attributes)
	end
	function methods.SetAttribute(self, name, value)
		if state[self].attributes[name] ~= value then
			state[self].attributes[name] = value
			fire(self, "@" .. name)
			fire(self, "AttributeChanged", name)
		end
	end
	function methods.GetAttributeChangedSignal(self, name)
		return signalOf(self, "@" .. name)
	end
	function methods.AddTag(self, tag)
		state[self].tags[tag] = true
	end
	function methods.RemoveTag(self, tag)
		state[self].tags[tag] = nil
	end
	function methods.HasTag(self, tag)
		return state[self].tags[tag] == true
	end
	function methods.GetTags(self)
		local list = {}
		for tag in state[self].tags do
			table.insert(list, tag)
		end
		return list
	end
	function methods.GetPivot(self)
		return state[self].props.CFrame or roblox.CFrame.new()
	end
	function methods.PivotTo(self, to)
		state[self].props.CFrame = to
	end
	function methods.GetScale()
		return 1
	end
	function methods.GetBoundingBox(self)
		return state[self].props.CFrame or roblox.CFrame.new(), roblox.Vector3.new(4, 4, 4)
	end
	return world
end

return Things

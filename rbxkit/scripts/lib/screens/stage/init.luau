--!nonstrict
-- The stage: one player's device made of plain Luau, for screens. It runs the real client modules, calculates the layout of
-- everything on the screen, lets time pass and presses buttons. No Studio, no pictures, no network, one second for a whole game.
--
--	local Stage = require("./stage")
--	local stage = Stage.new({ kit = KIT, size = { 667, 375 }, input = "Touch", roots = { ReplicatedStorage = "…/src/ReplicatedStorage" } })
--	local UI = stage.require("@game/ReplicatedStorage/Kit/Client/UI")
--	stage.go(function() UI.start(Style) … end)      stage.wait(1)
--	stage.press(button)      stage.key("B")         -- like a finger: false and the thing in the way when something covers it
--	stage.nodes()                                   -- the list that measure.mjs reads
--	stage.output                                    -- { kind = "print" | "warn" | "error", text }
--
-- It shows what is where, not how it looks: colours, fades and outlines are only listed. Pictures come from r-interface.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local Clock = require("@self/clock")
local Layout = require("@self/layout")
local Letters = require("@self/letters")
local Things = require("@self/things")

local Stage = {}

Stage.kit = string.match((string.gsub(debug.info(1, "s"), "\\", "/")), "^(.*)/scripts/lib/screens/stage") or "."

local opened = {} -- letters are read once
local compiled = {}
local sources = {} -- file -> text; read before the stage runs, because reading a file is a pause that only Lune can end
local function read(file: string): string
	if not sources[file] then
		sources[file] = fs.readFile(file)
	end
	return sources[file]
end

export type Plan = {
	kit: string?,
	size: { number }?, -- width and height in points, 844 x 390
	input: string?, -- "Touch", "KeyboardAndMouse", "Gamepad"
	top: number?, -- height of the bar of Roblox, 58
	sharp: number?, -- dots to the point: 2 or 3 on phones, 1 when missing (then words are widest)
	notch: { number }?, -- left, top, right, bottom: glass that is not usable
	calm: boolean?, -- the player asked for less motion
	roots: { [string]: string }?, -- service or path in the game -> folder or file
	patch: { [string]: { string } }?, -- file name -> { old, new }: a planted mistake
}

function Stage.new(plan: Plan?)
	local o = plan or {}
	local kit = o.kit or Stage.kit
	local stage = { output = {}, kit = kit }
	local function say(kind: string, text: string)
		table.insert(stage.output, { kind = kind, text = text })
	end
	local clock = Clock.new(function(problem, trace)
		say("error", problem .. (if trace and trace ~= "" then "\n" .. trace else ""))
	end)
	local noted = {}
	local function note(text: string)
		if not noted[text] then
			noted[text] = true
			say("warn", text)
		end
	end
	stage.clock = clock
	local world = Things.open(kit, clock, note)
	local state, new, set = world.state, world.new, world.set
	opened[kit] = opened[kit] or Letters.open(kit)
	local letters = opened[kit]
	local layout = Layout.open(world, letters)
	stage.letters, stage.state, stage.get = letters, state, layout.get
	local size = o.size or { 844, 390 }
	local top, notch = o.top or 58, o.notch or { 0, 0, 0, 0 }
	local Vector2, UDim2, Color3, Enum = roblox.Vector2, roblox.UDim2, roblox.Color3, roblox.Enum

	------------------------------------------------------------------------------------------------ services

	local game = new("DataModel")
	stage.game = game
	local services = {}
	local function service(name: string)
		if not services[name] then
			services[name] = new(name)
			services[name].Parent = game
		end
		return services[name]
	end
	stage.service = service
	local getters, methods = world.getters, world.methods
	methods["DataModel.GetService"] = function(_, name)
		return service(name)
	end
	methods["DataModel.FindService"] = methods["DataModel.GetService"]
	methods["DataModel.IsLoaded"] = function() return true end
	methods["DataModel.BindToClose"] = function() end
	getters.Workspace = function(_, mine) return if mine.class == "DataModel" then service("Workspace") else nil end

	local camera = new("Camera")
	set(camera, { ViewportSize = Vector2.new(size[1], size[2]), CFrame = roblox.CFrame.new(0, 20, 40), FieldOfView = 70 })
	camera.Parent = service("Workspace")
	service("Workspace").CurrentCamera = camera
	methods["Workspace.GetServerTimeNow"] = function() return 1_800_000_000 + clock.now end
	methods.WorldToViewportPoint = function(_, at)
		return roblox.Vector3.new(size[1] / 2 + at.X * 8, size[2] / 2 - at.Y * 8, 40), true
	end
	methods.WorldToScreenPoint = methods.WorldToViewportPoint

	local run = service("RunService")
	methods["RunService.IsClient"] = function() return true end
	methods["RunService.IsServer"] = function() return false end
	methods["RunService.IsStudio"] = function() return false end
	methods["RunService.IsRunning"] = function() return true end
	methods["RunService.BindToRenderStep"] = function(_, _, _, call) run.RenderStepped:Connect(call) end
	methods["RunService.UnbindFromRenderStep"] = function() end

	local players = service("Players")
	local me = new("Player")
	set(me, { Name = "Player", DisplayName = "Player", UserId = 1 })
	me.Parent = players
	set(players, { LocalPlayer = me })
	local playerGui = new("PlayerGui")
	playerGui.Parent = me
	stage.me, stage.gui = me, playerGui
	methods["Players.GetPlayers"] = function()
		return players:GetChildren()
	end
	methods["Players.GetPlayerByUserId"] = function(_, id)
		for _, player in players:GetChildren() do
			if player.UserId == id then
				return player
			end
		end
		return nil
	end
	methods["Players.GetUserThumbnailAsync"] = function() return "rbxasset://textures/ui/GuiImagePlaceholder.png", true end

	local gui = service("GuiService")
	set(gui, { ReducedMotionEnabled = o.calm == true, PreferredTransparency = 1, SelectedObject = nil, TopbarInset = roblox.Rect.new(notch[1] + 172, 0, size[1] - notch[3], top) })
	getters.ViewportDisplaySize = function() return Enum.DisplaySize[if size[2] < 600 then "Small" else "Medium"] end
	getters.PreferredTextSize = function() return Enum.PreferredTextSize.Medium end
	methods["GuiService.GetGuiInset"] = function() return Vector2.new(0, top), Vector2.new(0, 0) end
	methods["GuiService.IsTenFootInterface"] = function() return false end
	methods["GuiService.Select"] = function(_, object)
		-- the first button in it that can be chosen, the lowest SelectionOrder first
		local best, order = nil, math.huge
		for _, inner in object:GetDescendants() do
			if state[inner].info.up.GuiButton and layout.get(inner, "Selectable") and stage.shown(inner) and layout.get(inner, "SelectionOrder") < order then
				best, order = inner, layout.get(inner, "SelectionOrder")
			end
		end
		gui.SelectedObject = best
	end
	world.watchers.SelectedObject = function(self, object)
		if self ~= gui then
			return
		end
		local before = stage.selected
		stage.selected = object
		if before and state[before] then
			world.fire(before, "SelectionLost")
		end
		if object then
			world.fire(object, "SelectionGained")
		end
	end

	local input = service("UserInputService")
	set(input, { PreferredInput = Enum.PreferredInput[o.input or "Touch"], MouseEnabled = o.input == "KeyboardAndMouse", KeyboardEnabled = o.input == "KeyboardAndMouse", GamepadEnabled = o.input == "Gamepad" })
	methods["UserInputService.GetMouseLocation"] = function() return Vector2.new(size[1] / 2, size[2] / 2) end
	methods["UserInputService.GetStringForKeyCode"] = function(_, code) return code.Name end
	methods["UserInputService.IsKeyDown"] = function() return false end
	methods["UserInputService.GetFocusedTextBox"] = function() return nil end

	methods["TweenService.Create"] = function(_, object, info, goal)
		local tween = { Completed = world.signal(), Instance = object, TweenInfo = info }
		function tween.Play()
			clock:sleep(info.Time + info.DelayTime, coroutine.create(function()
				if not tween.off then
					for name, value in goal do
						object[name] = value
					end
					tween.Completed:Fire(Enum.PlaybackState.Completed)
				end
			end))
		end
		function tween.Cancel() tween.off = true end
		function tween.Pause() tween.off = true end
		function tween.Destroy() end
		return tween
	end
	methods["TweenService.GetValue"] = function(_, alpha) return alpha end

	stage.prices = {} -- id -> Robux; nothing: Roblox does not answer
	methods["MarketplaceService.GetProductInfoAsync"] = function(_, id)
		clock:sleep(0.1, coroutine.running())
		coroutine.yield()
		if not stage.prices[id] then
			error("MarketplaceService: no answer", 0)
		end
		return { PriceInRobux = stage.prices[id], IsForSale = true, Name = "", IconImageAssetId = 0 }
	end
	methods["MarketplaceService.GetProductInfo"] = methods["MarketplaceService.GetProductInfoAsync"]
	methods["MarketplaceService.UserOwnsGamePassAsync"] = function() return false end
	stage.asked = {}
	local function ask(name)
		return function(_, _, id)
			table.insert(stage.asked, { name, id })
		end
	end
	methods["MarketplaceService.PromptGamePassPurchase"] = ask("pass")
	methods["MarketplaceService.PromptProductPurchase"] = ask("product")
	stage.policy = { ArePaidRandomItemsRestricted = false, IsPaidItemTradingAllowed = true, IsSubjectToChinaPolicies = false, AreAdsAllowed = true, AllowedExternalLinkReferences = {} }
	methods["PolicyService.GetPolicyInfoForPlayerAsync"] = function() return stage.policy end
	methods["ContentProvider.PreloadAsync"] = function(_, list, tell)
		for _, one in list do
			if tell then
				tell(one, Enum.AssetFetchStatus.Success)
			end
		end
	end
	methods["ReplicatedFirst.RemoveDefaultLoadingScreen"] = function() end
	methods["StarterGui.SetCore"] = function() end
	methods["StarterGui.SetCoreGuiEnabled"] = function() end
	methods["TextService.GetTextSize"] = function(_, text, height, _, room)
		local laid = letters.lay(text, roblox.Font.new("rbxasset://fonts/families/SourceSansPro.json"), height, room.X, true)
		return Vector2.new(math.ceil(laid.w), math.ceil(laid.h))
	end
	local tagged = {}
	methods["CollectionService.GetTagged"] = function(_, tag)
		local list = {}
		for _, one in game:GetDescendants() do
			if one:HasTag(tag) then
				table.insert(list, one)
			end
		end
		return list
	end
	for _, name in { "Added", "Removed" } do
		methods[`CollectionService.GetInstance{name}Signal`] = function(_, tag)
			tagged[name .. tag] = tagged[name .. tag] or world.signal()
			return tagged[name .. tag]
		end
	end
	for _, name in { "ChatWindowConfiguration", "ChatInputBarConfiguration", "BubbleChatConfiguration" } do
		new(name).Parent = service("TextChatService")
	end

	-- What layout has found out, in the coordinates scripts see: (0, 0) lies below the bar of Roblox.
	local areaOf = nil -- a ScreenGui knows its size at once, everything in it after the first layout
	getters.AbsoluteSize = function(object, mine)
		if mine.box then
			return Vector2.new(mine.box.w, mine.box.h)
		elseif mine.class == "ScreenGui" and mine.parent == playerGui then
			local area = areaOf(object)
			return Vector2.new(area[3], area[4])
		end
		return Vector2.new(0, 0)
	end
	getters.AbsolutePosition = function(_, mine) return if mine.box then Vector2.new(mine.box.x, mine.box.y - top) else Vector2.new(0, 0) end
	getters.AbsoluteRotation = function(_, mine) return if mine.box then mine.box.turn else 0 end
	getters.TextBounds = function(_, mine) return if mine.words and not mine.words.hint then Vector2.new(mine.words.w, mine.words.h) else Vector2.new(0, 0) end
	getters.TextFits = function(_, mine) return not mine.words or (mine.words.w <= mine.words.room[1] + 0.5 and mine.words.h <= mine.words.room[2] + 0.5) end
	getters.AbsoluteWindowSize = function(_, mine) return if mine.window then Vector2.new(mine.window.w, mine.window.h) else Vector2.new(0, 0) end
	getters.AbsoluteCanvasSize = function(_, mine) return if mine.window then Vector2.new(mine.window.cw, mine.window.ch) else Vector2.new(0, 0) end
	getters.Position = function(_, mine) return if mine.info.up.BasePart then (mine.props.CFrame or roblox.CFrame.new()).Position else nil end
	getters.GuiState = function(_, mine) return mine.guiState or Enum.GuiState.Idle end

	------------------------------------------------------------------------------------------------ modules

	-- "ReplicatedStorage/Kit" -> a folder on the disk. The longest name that fits wins.
	local roots = {}
	for at, folder in o.roots or { ["ReplicatedStorage/Kit"] = kit .. "/core/ReplicatedStorage/Kit" } do
		table.insert(roots, { at = at, folder = folder })
	end
	table.sort(roots, function(a, b) return #a.at > #b.at end)
	local modules, files = {}, {} -- file -> object, object -> file
	local function clean(path: string): string
		return (path:gsub("%.client%.luau$", ""):gsub("%.server%.luau$", ""):gsub("%.luau$", ""):gsub("/init$", ""))
	end
	local function grow(at: string, folder: string)
		local parent = nil
		for i, word in string.split(at, "/") do
			local above = parent
			parent = if i == 1 then service(word) else (above:FindFirstChild(word) or false)
			if not parent then
				parent = new("Folder")
				parent.Name, parent.Parent = word, above
			end
		end
		return parent
	end
	local function hang(folder: string, parent)
		for _, name in fs.readDir(folder) do
			local path = folder .. "/" .. name
			if fs.isDir(path) then
				local inner = parent:FindFirstChild(name)
				if not inner then
					inner = new("Folder")
					inner.Name, inner.Parent = name, parent
				end
				hang(path, inner)
			elseif name:match("%.luau$") and not name:match("%.client%.luau$") and not name:match("%.server%.luau$") and name ~= "init.luau" then
				local module = new("ModuleScript")
				module.Name, module.Parent = clean(name), parent
				modules[path], files[module] = module, path
				read(path)
			end
		end
	end
	for i = #roots, 1, -1 do
		local root = roots[i]
		if fs.isDir(root.folder) then
			hang(root.folder, grow(root.at))
		elseif fs.isFile(root.folder) then
			local above, name = string.match(root.at, "^(.*)/([^/]+)$")
			local module = new("ModuleScript")
			local parent = grow(above)
			local old = parent:FindFirstChild(name)
			if old then
				old:Destroy()
			end
			module.Name, module.Parent = name, parent
			modules[root.folder], files[module] = module, root.folder
			read(root.folder)
		end
	end
	local function fileOf(path: string, from: string): string
		if path:sub(1, 6) == "@game/" then
			local rest = path:sub(7)
			for _, root in roots do
				if rest == root.at then
					return root.folder
				elseif rest:sub(1, #root.at + 1) == root.at .. "/" then
					local file = root.folder .. rest:sub(#root.at + 1) .. ".luau"
					if sources[file] then
						return file
					end
				end
			end
			error(`There is no module "{path}".`, 0)
		end
		local words = {}
		for word in string.gmatch((string.match(from, "^(.*)/") or "") .. "/" .. path, "[^/]+") do
			if word == ".." then
				table.remove(words)
			elseif word ~= "." then
				table.insert(words, word)
			end
		end
		local file = (if from:sub(1, 1) == "/" then "/" else "") .. table.concat(words, "/") .. ".luau"
		if not sources[file] then
			error(`There is no module "{path}" for {from}.`, 0)
		end
		return file
	end

	local env = {}
	for _, name in { "Color3", "ColorSequence", "ColorSequenceKeypoint", "NumberSequence", "NumberSequenceKeypoint", "NumberRange", "UDim", "UDim2", "Vector2", "Vector3", "CFrame", "Rect", "Font", "BrickColor", "Ray", "Region3", "PhysicalProperties", "Content" } do
		env[name] = (roblox :: any)[name]
	end
	env.Enum = Enum
	env.game, env.workspace = game, service("Workspace")
	env.Instance = { new = function(class, parent)
		local object = new(class)
		if state[object].info.members.Name == nil then
			error(`Unable to create an Instance of type "{class}"`, 2)
		end
		if parent then
			object.Parent = parent
		end
		return object
	end, fromExisting = function(object) return object:Clone() end }
	env.TweenInfo = { new = function(time, style, direction, count, back, delay)
		return { Time = time or 1, EasingStyle = style, EasingDirection = direction, RepeatCount = count or 0, Reverses = back or false, DelayTime = delay or 0 }
	end }
	env.Random = { new = function()
		local at = 7
		local self = {}
		function self:NextNumber(low, high)
			at = (at * 16807) % 2147483647
			return (low or 0) + (at / 2147483647) * ((high or 1) - (low or 0))
		end
		function self:NextInteger(low, high) return low + math.floor(self:NextNumber() * (high - low + 1)) end
		return self
	end }
	env.task = clock:library()
	env.wait, env.spawn, env.delay = nil, nil, nil
	env.os = { clock = function() return clock.now end, time = function(...) return if ... then os.time(...) else 1_800_000_000 + math.floor(clock.now) end, date = os.date, difftime = os.difftime }
	env.time = function() return clock.now end
	env.tick = env.time
	env.typeof = function(value)
		if state[value] then
			return "Instance"
		end
		local mark = type(value) == "table" and getmetatable(value)
		return if type(mark) == "table" and rawget(mark, "__type") then mark.__type else typeof(value)
	end
	env.type = function(value) -- an object of Roblox is no table: code that tells lists from objects asks this
		return if state[value] then "userdata" else type(value)
	end
	local function words(...): string
		local list = table.pack(...)
		for i = 1, list.n do
			list[i] = tostring(list[i])
		end
		return table.concat(list, " ")
	end
	env.print = function(...) say("print", words(...)) end
	env.warn = function(...) say("warn", words(...)) end
	stage.globals = env -- what a script sees: Instance, UDim2, task and so on

	local loaded = {}
	local function load(file: string)
		if loaded[file] == nil then
			loaded[file] = "loading"
			local own = table.clone(env)
			own.script = modules[file]
			if not own.script then
				own.script = new("ModuleScript")
				own.script.Name = clean(string.match(file, "([^/]+)$"))
			end
			own.require = function(other)
				if state[other] then
					return load(files[other] or error(`{other:GetFullName()} is not a module of this stage.`, 2))
				end
				return load(fileOf(other, file))
			end
			local name = clean(string.match(file, "([^/]+)$"))
			local patch = o.patch and o.patch[name]
			if not compiled[file] or patch then
				local source = read(file)
				if patch then
					local from, to = string.find(source, patch[1], 1, true)
					if not from then
						error(`the planted mistake does not fit any more: "{patch[1]}" is not in {file}`, 0)
					end
					source = source:sub(1, from - 1) .. patch[2] .. source:sub(to + 1)
				end
				local code = luau.compile(source, { optimizationLevel = 1, debugLevel = 1 })
				if patch then
					loaded[file] = { value = luau.load(code, { debugName = name, environment = own })() }
					return loaded[file].value
				end
				compiled[file] = code
			end
			loaded[file] = { value = luau.load(compiled[file], { debugName = name, environment = own })() }
		elseif loaded[file] == "loading" then
			error(`{file} loads itself in a circle.`, 0)
		end
		return loaded[file].value
	end
	stage.read = read -- a file outside of the roots, for example a story: read it before stage.go
	stage.load = load
	stage.require = function(path)
		return load(if state[path] then files[path] else fileOf(path, kit .. "/x"))
	end

	------------------------------------------------------------------------------------------------ time and layout

	local AREAS = {
		None = { 0, 0, size[1], size[2] },
		DeviceSafeInsets = { notch[1], notch[2], size[1] - notch[1] - notch[3], size[2] - notch[2] - notch[4] },
		CoreUISafeInsets = { notch[1], math.max(top, notch[2]), size[1] - notch[1] - notch[3], size[2] - math.max(top, notch[2]) - notch[4] },
		TopbarSafeInsets = { notch[1] + 172, notch[2], size[1] - notch[1] - notch[3] - 172, top },
	}
	function areaOf(gui)
		return AREAS[if state[gui].props.IgnoreGuiInset then "None" else layout.get(gui, "ScreenInsets").Name]
	end
	function stage.layout()
		for _ = 1, 24 do
			if not world.changed then
				return
			end
			world.changed = false
			local guis = {}
			for i, one in playerGui:GetChildren() do
				if state[one].class == "ScreenGui" and layout.get(one, "Enabled") then
					table.insert(guis, { one, areaOf(one), layout.get(one, "DisplayOrder"), i })
				end
			end
			table.sort(guis, function(a, b)
				return if a[3] ~= b[3] then a[3] < b[3] else a[4] < b[4]
			end)
			letters.sharp = o.sharp or 1
			for _, told in layout.run(guis) do
				world.tell(told[1], told[2])
			end
			clock:settle()
		end
		note("The layout never comes to rest: something changes a size each time the size changes.")
	end

	function stage.wait(seconds: number)
		local stop = clock.now + seconds - 1e-6
		repeat
			clock.now += clock.frame
			for _, name in { "PreRender", "RenderStepped", "PreAnimation", "PreSimulation", "Stepped", "PostSimulation", "Heartbeat" } do
				world.fire(run, name, if name == "Stepped" then clock.now else clock.frame, clock.frame)
			end
			clock:settle()
			clock:wake()
			clock:settle()
			stage.layout()
		until clock.now >= stop
	end

	-- Runs a function that may wait; gives back what it returns.
	function stage.go(call, ...)
		local result = nil
		local args = table.pack(...)
		local before = #stage.output
		local thread = clock:spawn(function()
			result = table.pack(call(table.unpack(args, 1, args.n)))
		end)
		clock:settle()
		stage.layout()
		local stop = clock.now + 30
		while not result do
			for i = before + 1, #stage.output do
				if stage.output[i].kind == "error" then
					return nil
				end
			end
			if clock.now > stop then
				say("error", "Still waiting after 30 seconds of game time.\n" .. debug.traceback(thread))
				return nil
			end
			stage.wait(0.05)
		end
		return table.unpack(result, 1, result.n)
	end

	------------------------------------------------------------------------------------------------ what is seen, fingers and keys

	function stage.seen(object): boolean
		return state[object].box ~= nil and stage.shown(object)
	end
	-- Nothing above it is switched off. True also before it was laid out.
	function stage.shown(object): boolean
		local at = object
		while at and at ~= playerGui do
			local mine = state[at]
			if mine.info.up.GuiObject and not layout.get(at, "Visible") or mine.class == "ScreenGui" and not layout.get(at, "Enabled") then
				return false
			end
			at = mine.parent
		end
		return at == playerGui
	end

	-- What catches a finger at a point of the screen: the uppermost button or active thing.
	function stage.at(x: number, y: number)
		local best, order = nil, -1
		for _, object in playerGui:GetDescendants() do
			local mine = state[object]
			local box = mine.box
			if box and mine.info.up.GuiObject and box.order > order and x >= box.x and x < box.x + box.w and y >= box.y and y < box.y + box.h
				and x >= box.clip[1] and x < box.clip[3] and y >= box.clip[2] and y < box.clip[4] and (mine.info.up.GuiButton or mine.info.up.TextBox or mine.props.Active) and layout.get(object, "Interactable") ~= false and stage.seen(object) then
				best, order = object, box.order
			end
		end
		return best
	end

	local function event(kind: string, code: string?, x: number?, y: number?)
		return { UserInputType = Enum.UserInputType[kind], KeyCode = if code then Enum.KeyCode[code] else { Name = "Unknown", Value = 0 }, Position = roblox.Vector3.new(x or 0, (y or 0) - top, 0), UserInputState = Enum.UserInputState.Begin, Delta = roblox.Vector3.new() }
	end

	-- A finger on the middle of the thing. Gives back false and what lies in the way when something covers it.
	function stage.press(object, seconds: number?)
		stage.layout()
		if not stage.seen(object) then
			return false, "it cannot be seen"
		end
		local box = state[object].box
		local x, y = box.x + box.w / 2, box.y + box.h / 2
		local hit = stage.at(x, y)
		if hit ~= object and not (hit and hit:IsDescendantOf(object)) then
			return false, hit and hit:GetFullName() or "the world"
		end
		return stage.tap(x, y, seconds)
	end

	-- A finger on a point of the screen, whatever is there.
	function stage.tap(x: number, y: number, seconds: number?)
		stage.layout()
		local hit = stage.at(x, y)
		if not hit then
			world.fire(input, "InputBegan", event("Touch", nil, x, y), false)
			clock:settle()
			return false, "the world"
		end
		local begun = event(if o.input == "KeyboardAndMouse" then "MouseButton1" else "Touch", nil, x, y)
		world.fire(input, "InputBegan", begun, true)
		world.fire(hit, "InputBegan", begun)
		world.fire(hit, "MouseButton1Down", x, y)
		state[hit].guiState = Enum.GuiState.Press
		world.tell(hit, "GuiState")
		clock:settle()
		stage.wait(seconds or 0.05)
		state[hit].guiState = Enum.GuiState.Idle
		world.tell(hit, "GuiState")
		world.fire(hit, "InputEnded", begun)
		world.fire(input, "InputEnded", begun, true)
		if not state[hit].dead then
			world.fire(hit, "MouseButton1Up", x, y)
			world.fire(hit, "MouseButton1Click")
			world.fire(hit, "Activated", begun, 1)
		end
		clock:settle()
		stage.layout()
		return true
	end

	function stage.key(code: string)
		world.fire(input, "InputBegan", event(if code:match("^Button") or code:match("^DPad") then "Gamepad1" else "Keyboard", code), false)
		clock:settle()
		stage.layout()
	end

	-- Other glass, for example a turned phone or another window size.
	function stage.resize(w: number, h: number)
		size[1], size[2] = w, h
		AREAS.None[3], AREAS.None[4] = w, h
		AREAS.DeviceSafeInsets[3], AREAS.DeviceSafeInsets[4] = w - notch[1] - notch[3], h - notch[2] - notch[4]
		AREAS.CoreUISafeInsets[3], AREAS.CoreUISafeInsets[4] = w - notch[1] - notch[3], h - math.max(top, notch[2]) - notch[4]
		AREAS.TopbarSafeInsets[3] = w - notch[1] - notch[3] - 172
		set(camera, { ViewportSize = Vector2.new(w, h) })
		world.tell(camera, "ViewportSize")
		clock:settle()
		stage.layout()
	end

	------------------------------------------------------------------------------------------------ the list for measure.mjs

	local function rgb(color)
		return { color.R, color.G, color.B }
	end
	function stage.nodes()
		stage.layout()
		local list, ids, count = {}, setmetatable({}, { __mode = "k" }), 0
		local get = layout.get
		local function walk(object, layer: number, root: string, path: string)
			count += 1
			ids[object] = count
			local mine = state[object]
			local box, up = mine.box, mine.info.up
			local entry = { id = count, parent = if mine.parent ~= playerGui then ids[mine.parent] else nil, name = mine.props.Name, class = mine.class, path = path, gui = root, layer = layer, x = box.x, y = box.y, w = box.w, h = box.h, shown = true, order = layer * 1e5 + (box.order or 0), turn = box.turn, strokes = {}, corner = 0, border = 0, scroll = nil, image = false, button = up.GuiButton == true or up.TextBox == true }
			if math.abs(box.clip[1]) < 1e6 then
				entry.clip = { box.clip[1], box.clip[2], math.max(0, box.clip[3] - box.clip[1]), math.max(0, box.clip[4] - box.clip[2]) }
			end
			if up.GuiObject then
				entry.ground = { rgb = rgb(get(object, "BackgroundColor3")), alpha = 1 - get(object, "BackgroundTransparency") }
				entry.border = if entry.ground.alpha > 0 then get(object, "BorderSizePixel") else 0
				entry.active = entry.button and get(object, "Interactable") ~= false
				if up.GuiButton then
					entry.auto = get(object, "AutoButtonColor") and mine.props.AutoButtonColor == nil
				end
			end
			if up.ImageLabel or up.ImageButton then
				entry.image = get(object, "Image") ~= ""
			end
			if mine.window then
				entry.scroll = { mine.window.cw, mine.window.ch }
			end
			for _, kid in mine.kids do
				local one = state[kid]
				if one.class == "UIStroke" and get(kid, "Enabled") ~= false then
					table.insert(entry.strokes, { rgb = rgb(get(kid, "Color")), wide = get(kid, "Thickness") * box.s, alpha = 1 - get(kid, "Transparency"), words = get(kid, "ApplyStrokeMode").Name == "Contextual" and (up.TextLabel or up.TextButton or up.TextBox) == true, at = get(kid, "BorderStrokePosition").Name })
				elseif one.class == "UICorner" then
					local radius = get(kid, "CornerRadius")
					entry.corner = math.min(radius.Scale * math.min(box.w, box.h) + radius.Offset * box.s, math.min(box.w, box.h) / 2)
				elseif one.class == "UIGradient" and get(kid, "Enabled") ~= false then
					local colors, clear = {}, {}
					for i, point in get(kid, "Color").Keypoints do
						colors[i] = { point.Time, point.Value.R, point.Value.G, point.Value.B }
					end
					for i, point in get(kid, "Transparency").Keypoints do
						clear[i] = { point.Time, point.Value }
					end
					local offset = get(kid, "Offset")
					entry.gradient = { colors = colors, clear = clear, turn = get(kid, "Rotation"), scale = get(kid, "Scale"), kind = get(kid, "Type").Name, tile = get(kid, "TileMode").Name, offset = { offset.X, offset.Y } }
				end
			end
			local words = mine.words
			if words then
				entry.text = { words = words.text, px = words.px, w = words.w, h = words.h, x = words.x, y = words.y, lines = words.lines, rgb = rgb(get(object, if words.hint then "PlaceholderColor3" else "TextColor3")), alpha = 1 - get(object, "TextTransparency"), room = words.room, scaled = get(object, "TextScaled"), wrapped = get(object, "TextWrapped"), cut = words.split and get(object, "TextScaled"), font = string.match(get(object, "FontFace").Family, "([^/]+)%.json$"), cap = words.cap, dots = words.dots }
			end
			table.insert(list, entry)
			for _, kid in mine.kids do
				if state[kid].box and state[kid].info.up.GuiObject and get(kid, "Visible") then
					walk(kid, layer, root, path .. "." .. state[kid].props.Name)
				end
			end
		end
		local guis = {}
		for i, one in playerGui:GetChildren() do
			if state[one].class == "ScreenGui" and layout.get(one, "Enabled") and state[one].box then
				table.insert(guis, { one, layout.get(one, "DisplayOrder"), i })
			end
		end
		table.sort(guis, function(a, b)
			return if a[2] ~= b[2] then a[2] < b[2] else a[3] < b[3]
		end)
		for i, one in guis do
			walk(one[1], i, state[one[1]].props.Name, state[one[1]].props.Name)
		end
		return list
	end

	return stage
end

return Stage

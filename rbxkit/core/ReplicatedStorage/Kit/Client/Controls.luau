--!strict
-- @part controls | one action for key, gamepad and touch button at once; hints that show the right key; players may change keys | needs clock, comfort, sums
--
--	Controls.bind("dash", { "LeftShift", "ButtonX" }, { icon = "bolt", text = "Dash" }, function() dash() end)
--	Controls.bind("reel", { "E", "ButtonY" }, { icon = "rod" }, function() pull(true) end, function() pull(false) end)    -- hold and let go
--	Controls.hint("dash", 28).Parent = frame         -- shows Shift, X or the button on the screen, and changes with the device
--	Controls.cooldown("dash", 4)                      -- the touch button counts down and does nothing meanwhile
--	Controls.fill("slam", 0.6)                        -- how far the button is filled while he holds it, 0 to 1
--	{ hidden = true } in the button: it begins hidden, Controls.show brings it. Two actions that never show together may share a key.
--	Controls.pause(true)                              -- while the camera flies; under windows, questions and talks of UI it rests by itself
--	Controls.change("dash", function(key) ... end)    -- the next key the player presses; Controls.saved() for his data
--
-- keys: names of Enum.KeyCode, at most one for the keyboard or mouse and one for the gamepad. It uses the Input Action System
-- (InputContext, InputAction, InputBinding). Walking, jumping and the camera stay with Roblox. Client only.
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Clock = require("./Clock")
local Sums = require("./Sums")

export type Button = { icon: string?, text: string?, order: number?, big: boolean?, hidden: boolean?, gui: GuiButton? }
type Action = {
	name: string, action: InputAction, board: InputBinding, pad: InputBinding, touch: InputBinding, first: { string }, button: Button?, gui: GuiButton?,
	press: ((boolean) -> ())?, let: ((boolean) -> ())?, ready: number, long: number, shown: boolean, own: boolean, veil: Frame?, time: TextLabel?, fill: number,
}

local Controls = {}

-- Keys that Roblox uses itself; the kit refuses them, because the game would fight with the chat, the menu or the walking.
local TAKEN: { [string]: string } = {
	Escape = "the Roblox menu", F9 = "the console", F11 = "the full screen", F12 = "the recorder", Slash = "the chat", Tab = "the list of players", W = "walking", A = "walking", S = "walking", D = "walking",
	Up = "walking", Down = "walking", Left = "the camera", Right = "the camera", Space = "jumping", I = "the camera", O = "the camera", BackSlash = "the menu choice", ButtonStart = "the Roblox menu",
	ButtonSelect = "the menu choice", ButtonA = "jumping", ButtonR3 = "the camera", Thumbstick1 = "walking", Thumbstick2 = "the camera",
}
Controls.FREE = { keyboard = { "E", "Q", "F", "R", "G", "C", "V", "X", "Z", "LeftShift", "LeftControl", "MouseLeftButton" }, gamepad = { "ButtonX", "ButtonY", "ButtonB", "ButtonL2", "ButtonR2", "ButtonL3", "DPadUp", "DPadDown" } }

local SHORT: { [string]: string } = {
	LeftShift = "Shift", RightShift = "Shift", LeftControl = "Ctrl", RightControl = "Ctrl", MouseLeftButton = "Click", MouseRightButton = "Right click", MouseMiddleButton = "Wheel", Return = "Enter",
	ButtonX = "X", ButtonY = "Y", ButtonB = "B", ButtonA = "A", ButtonL1 = "LB", ButtonR1 = "RB", ButtonL2 = "LT", ButtonR2 = "RT", ButtonL3 = "L3", ButtonR3 = "R3", DPadUp = "Up", DPadDown = "Down", DPadLeft = "Left", DPadRight = "Right",
}

local context: InputContext
local actions: { [string]: Action } = {}
local order: { string } = {}
local layer: ScreenGui?
local hints: { { label: TextLabel, image: ImageLabel, name: string } } = {}
local paused = 0
local open = false -- a window, a question or a talk of the interface is open: the attribute "WindowOpen" of the PlayerGui says so
local function resting(): boolean
	return paused > 0 or open
end
local waiting: { name: string, link: RBXScriptConnection, done: ((string?, string?) -> ())? }? = nil

local function keyCode(name: string | Enum.KeyCode): Enum.KeyCode
	if typeof(name) == "EnumItem" then
		return name :: Enum.KeyCode
	end
	local ok, code = pcall(function()
		return (Enum.KeyCode :: any)[name]
	end)
	if not ok or not code then
		error(`There is no key "{name}". Names are those of Enum.KeyCode: E, LeftShift, MouseLeftButton, ButtonX`, 3)
	end
	return code
end

local function ofPad(code: Enum.KeyCode): boolean
	return string.find(code.Name, "^Button") ~= nil or string.find(code.Name, "^DPad") ~= nil or string.find(code.Name, "^Thumbstick") ~= nil
end

function Controls.device(): "keyboard" | "gamepad" | "touch"
	local now = UserInputService.PreferredInput
	return if now == Enum.PreferredInput.Touch then "touch" elseif now == Enum.PreferredInput.Gamepad then "gamepad" else "keyboard"
end

----------------------------------------------------------------------------------------------- touch buttons

-- Around the jump button of Roblox: first ring left of it and above it, then the second ring. Small phones get 58, others 78 pixels.
local RING = { { 1, 180 }, { 1, 128 }, { 1, 76 }, { 2, 168 }, { 2, 138 }, { 2, 108 }, { 2, 78 } }
local function lay()
	if not layer then
		return
	end
	local view = (layer :: ScreenGui).AbsoluteSize
	local small = math.min(view.X, view.Y) <= 500
	local jump = if small then 35 else 60
	local middle = if small then Vector2.new(-60, -55) else Vector2.new(-110, -150)
	local pad = (layer :: ScreenGui).Parent and ((layer :: ScreenGui).Parent :: Instance):FindFirstChild("TouchGui")
	local knob = pad and pad:FindFirstChild("JumpButton", true)
	if knob and knob:IsA("GuiObject") and knob.AbsoluteSize.X > 10 then -- where it really stands: Roblox has two layouts
		jump = knob.AbsoluteSize.X / 2
		middle = knob.AbsolutePosition + knob.AbsoluteSize / 2 - ((layer :: ScreenGui).AbsolutePosition + view)
	end
	local size = if small then 58 else 78
	local list = {}
	for _, name in order do
		local a = actions[name]
		if a.gui and a.own then
			table.insert(list, a)
		end
	end
	table.sort(list, function(a: any, b: any)
		return ((a.button :: Button).order or 9) < ((b.button :: Button).order or 9)
	end)
	local touch = Controls.device() == "touch"
	local place = 0
	for _, a in list do
		local gui = a.gui :: GuiButton
		gui.Visible = touch and a.shown and not resting()
		if gui.Visible then
			place = math.min(place + 1, #RING)
			local ring = RING[place]
			local far = jump + size / 2 + 12 + (ring[1] - 1) * (size + 10)
			local w = math.rad(ring[2])
			local own = if (a.button :: Button).big then size * 1.25 else size
			gui.Size = UDim2.fromOffset(own, own)
			gui.Position = UDim2.new(1, middle.X + math.cos(w) * far, 1, middle.Y - math.sin(w) * far)
		end
	end
end

local function makeButton(name: string, o: Button): GuiButton
	if not layer then
		local gui = Instance.new("ScreenGui")
		gui.Name, gui.DisplayOrder, gui.ResetOnSpawn, gui.IgnoreGuiInset = "TouchButtons", 8, false, true
		gui.ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets
		gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
		gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(lay)
		layer = gui
	end
	local gui, round, line, scale = Instance.new("TextButton"), Instance.new("UICorner"), Instance.new("UIStroke"), Instance.new("UIScale")
	gui.Name, gui.Text, gui.AutoButtonColor, gui.AnchorPoint = name, "", false, Vector2.new(0.5, 0.5)
	gui.BackgroundColor3, gui.BackgroundTransparency = Color3.fromHex("#14161C"), 0.45
	round.CornerRadius, round.Parent = UDim.new(1, 0), gui
	line.Thickness, line.Color, line.Transparency, line.ApplyStrokeMode, line.Parent = 2.5, Color3.new(1, 1, 1), 0.25, Enum.ApplyStrokeMode.Border, gui
	scale.Parent = gui
	local UI = script.Parent and script.Parent:FindFirstChild("UI")
	local drawn = false
	if o.icon and UI then
		drawn = pcall(function()
			local icon = ((require :: any)(UI) :: any).icon(o.icon, 34)
			icon.AnchorPoint, icon.Position = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5)
			icon.Parent = gui
		end)
	end
	if not drawn then
		gui.Text, gui.TextColor3, gui.TextScaled = o.text or name, Color3.new(1, 1, 1), true
		gui.FontFace = Font.fromEnum(Enum.Font.GothamBold)
		local pad, most = Instance.new("UIPadding"), Instance.new("UITextSizeConstraint")
		pad.PaddingLeft, pad.PaddingRight, pad.PaddingTop, pad.PaddingBottom = UDim.new(0.12, 0), UDim.new(0.12, 0), UDim.new(0.3, 0), UDim.new(0.3, 0)
		most.MaxTextSize = 18
		pad.Parent, most.Parent = gui, gui
	end
	gui.Parent = layer
	return gui
end

----------------------------------------------------------------------------------------------- hints

local function binding(a: Action): InputBinding
	local device = Controls.device()
	return if device == "touch" then a.touch elseif device == "gamepad" then a.pad else a.board
end

-- "Shift", "X", "Dash": what the player has to press now, as a word.
function Controls.text(name: string): string
	local a = actions[name]
	if not a then
		return ""
	end
	local one = binding(a)
	if one == a.touch then
		return if a.button and a.button.text then a.button.text else "Tap"
	end
	local code = one.KeyCode
	if code == Enum.KeyCode.None then
		return "-"
	end
	local own = SHORT[code.Name]
	if own then
		return own
	end
	local word = UserInputService:GetStringForKeyCode(code) -- the letter of the player's own keyboard
	return if word ~= "" then word else code.Name
end

local function drawHint(hint: any)
	local a = actions[hint.name]
	local image = ""
	if a then
		local one = binding(a)
		if one == a.pad and one.KeyCode ~= Enum.KeyCode.None then
			image = UserInputService:GetImageForKeyCode(one.KeyCode) -- the sign of the player's own controller
		end
	end
	hint.image.Image, hint.image.Visible = image, image ~= ""
	hint.label.Text = if image ~= "" then "" else Controls.text(hint.name)
	hint.label.BackgroundTransparency = if image ~= "" then 1 else 0
	local line = hint.label:FindFirstChildOfClass("UIStroke")
	if line then
		line.Enabled = image == ""
	end
end

local function drawHints()
	for i = #hints, 1, -1 do
		if hints[i].label:IsDescendantOf(game) or hints[i].label.Parent == nil then
			drawHint(hints[i])
		else
			table.remove(hints, i)
		end
	end
end

-- A small key cap for prompts, tips and settings. It changes by itself when the player takes another device or another key.
function Controls.hint(name: string, size: number?): TextLabel
	local high = size or 28
	local label, round, line, pad, image = Instance.new("TextLabel"), Instance.new("UICorner"), Instance.new("UIStroke"), Instance.new("UIPadding"), Instance.new("ImageLabel")
	label.Name, label.Size, label.AutomaticSize = "Key", UDim2.fromOffset(high, high), Enum.AutomaticSize.X
	label.BackgroundColor3, label.TextColor3, label.TextSize = Color3.fromHex("#F7F3EA"), Color3.fromHex("#2B2620"), math.floor(high * 0.58)
	label.FontFace = Font.fromEnum(Enum.Font.GothamBold)
	round.CornerRadius, round.Parent = UDim.new(0, math.floor(high * 0.24)), label
	line.Thickness, line.Color, line.Parent = 2, Color3.fromHex("#2B2620"), label
	pad.PaddingLeft, pad.PaddingRight, pad.Parent = UDim.new(0, math.floor(high * 0.24)), UDim.new(0, math.floor(high * 0.24)), label
	image.Size, image.AnchorPoint, image.Position, image.BackgroundTransparency = UDim2.fromOffset(high, high), Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5), 1
	image.Parent = label
	local hint = { label = label, image = image, name = name }
	table.insert(hints, hint)
	drawHint(hint)
	return label
end

----------------------------------------------------------------------------------------------- actions

local running = false
local function everyPicture()
	local now = Clock.real
	for _, a in actions do
		if a.veil then
			local rest = a.ready - now
			local veil, time = a.veil :: Frame, a.time :: TextLabel
			veil.Visible, time.Visible = rest > 0 or a.fill > 0, rest > 0
			veil.BackgroundColor3 = if rest > 0 then Color3.new() else Color3.new(1, 1, 1)
			if rest <= 0 and a.fill > 0 then
				veil.Size = UDim2.fromScale(1, a.fill)
			end
			if rest > 0 then
				veil.Size = UDim2.fromScale(1, math.clamp(rest / math.max(a.long, 0.01), 0, 1))
				time.Text = if rest >= 1 then tostring(math.ceil(rest)) else string.format("%.1f", rest)
			end
		end
	end
end

local function prepareOnce()
	if context then
		return
	end
	local folder = ReplicatedStorage:FindFirstChild("Inputs") or Instance.new("Folder")
	folder.Name = "Inputs"
	context = Instance.new("InputContext")
	context.Name = "Gameplay"
	context.Parent = folder
	folder.Parent = ReplicatedStorage
	UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(function()
		lay()
		drawHints()
	end)
	-- nobody slams a tower by pressing "Buy": under an open window every action rests by itself
	task.spawn(function()
		local gui = Players.LocalPlayer:WaitForChild("PlayerGui")
		local function see()
			open = gui:GetAttribute("WindowOpen") == true
			context.Enabled = not resting()
			lay()
		end
		gui:GetAttributeChangedSignal("WindowOpen"):Connect(see)
		see()
	end)
end

local function squeeze(gui: GuiButton, down: boolean)
	local scale = gui:FindFirstChildOfClass("UIScale")
	if scale then
		scale.Scale = if down then 0.9 else 1
	end
	gui.BackgroundTransparency = if down then 0.2 else 0.45
end

function Controls.bind(name: string, keys: { string | Enum.KeyCode }, button: Button?, press: ((boolean) -> ())?, let: ((boolean) -> ())?)
	prepareOnce()
	if actions[name] then
		Controls.unbind(name)
	end
	local action = Instance.new("InputAction")
	action.Name, action.Type = name, Enum.InputActionType.Bool
	if button and button.text then
		action.DisplayName = button.text
	end
	local function one(title: string): InputBinding
		local made = Instance.new("InputBinding")
		made.Name, made.Parent = title, action
		return made
	end
	local a: Action = {
		name = name, action = action, board = one("Keyboard"), pad = one("Gamepad"), touch = one("Touch"), first = { "None", "None" }, button = button, gui = nil,
		press = press, let = let, ready = 0, long = 0, shown = true, own = false, veil = nil, time = nil, fill = 0,
	}
	local hidden = button ~= nil and button.hidden == true
	for _, key in keys do
		local code = keyCode(key)
		local why = TAKEN[code.Name]
		if why then
			error(`"{code.Name}" belongs to {why}. Free keys: {table.concat(Controls.FREE.keyboard, " ")}; gamepad: {table.concat(Controls.FREE.gamepad, " ")}`, 2)
		end
		for _, other in actions do
			if (other.board.KeyCode == code or other.pad.KeyCode == code) and not hidden and other.shown then
				warn(`Controls: {code.Name} is used by "{other.name}" and by "{name}"; both will run.`)
			end
		end
		if ofPad(code) then
			a.pad.KeyCode = code
			a.first[2] = code.Name
		else
			a.board.KeyCode = code
			a.first[1] = code.Name
		end
	end
	if button then
		a.own = button.gui == nil
		local gui = button.gui or makeButton(name, button)
		a.gui = gui
		a.touch.UIButton = gui
		if a.own then
			local veil, round, time = Instance.new("Frame"), Instance.new("UICorner"), Instance.new("TextLabel")
			veil.Name, veil.AnchorPoint, veil.Position, veil.BackgroundColor3, veil.BackgroundTransparency, veil.BorderSizePixel, veil.Visible = "Rest", Vector2.new(0, 1), UDim2.fromScale(0, 1), Color3.new(), 0.35, 0, false
			round.CornerRadius, round.Parent = UDim.new(1, 0), veil
			time.Name, time.Size, time.BackgroundTransparency, time.TextColor3, time.TextSize, time.Visible = "Time", UDim2.fromScale(1, 1), 1, Color3.new(1, 1, 1), 22, false
			time.FontFace = Font.fromEnum(Enum.Font.GothamBold)
			veil.Parent, time.Parent = gui, gui
			a.veil, a.time = veil, time
		end
	end
	action.Pressed:Connect(function()
		if UserInputService:GetFocusedTextBox() or waiting then
			return -- he is typing, or choosing a new key
		end
		if a.gui and a.own then
			squeeze(a.gui, true)
		end
		if a.press and Clock.real >= a.ready then
			a.press(true)
		end
	end)
	action.Released:Connect(function()
		if a.gui and a.own then
			squeeze(a.gui, false)
		end
		if a.let then
			a.let(false)
		end
	end)
	if hidden then
		a.shown, action.Enabled = false, false
	end
	action.Parent = context
	actions[name] = a
	table.insert(order, name)
	if not running then
		running = true
		Clock.each(everyPicture, 45)
	end
	lay()
	drawHints()
end

function Controls.unbind(name: string)
	local a = actions[name]
	if a then
		a.action:Destroy()
		if a.gui and a.own then
			a.gui:Destroy()
		end
		actions[name] = nil
		table.remove(order, table.find(order, name) or 1)
		lay()
		drawHints()
	end
end

-- Is the key or the button held now?
function Controls.down(name: string): boolean
	local a = actions[name]
	return a ~= nil and not resting() and a.action:GetState() == true
end

-- Shows or hides the touch button and switches the action with it: "Reel" only while a fish is on the hook.
function Controls.show(name: string, on: boolean)
	local a = actions[name]
	if a then
		a.shown = on
		a.action.Enabled = on
		lay()
	end
end

function Controls.cooldown(name: string, seconds: number)
	local a = actions[name]
	if a then
		a.ready, a.long = Clock.real + seconds, seconds
	end
end

function Controls.fill(name: string, share: number)
	local a = actions[name]
	if a then
		a.fill = math.clamp(share, 0, 1)
	end
end

-- Nothing happens while at least one part of the game wants a pause. Each true needs its false.
function Controls.pause(on: boolean)
	prepareOnce()
	paused = math.max(0, paused + (if on then 1 else -1))
	context.Enabled = not resting()
	lay()
end

----------------------------------------------------------------------------------------------- other keys

local function swap(name: string, code: Enum.KeyCode): string?
	local a = actions[name]
	local pad = ofPad(code)
	local mine = if pad then a.pad else a.board
	for _, other in actions do
		local theirs = if pad then other.pad else other.board
		if other ~= a and theirs.KeyCode == code then -- the other action gets the key that becomes free
			theirs.KeyCode = mine.KeyCode
			mine.KeyCode = code
			return other.name
		end
	end
	mine.KeyCode = code
	return nil
end

-- Waits for the next key of the player. done(key, other): key = nil when he pressed Escape or a key of Roblox; other = the action
-- that got the old key instead.
function Controls.change(name: string, done: ((key: string?, other: string?) -> ())?)
	if not actions[name] then
		error(`There is no action "{name}"`, 2)
	end
	if waiting then
		waiting.link:Disconnect()
	end
	local link = UserInputService.InputBegan:Connect(function(input)
		local code = input.KeyCode
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch or code == Enum.KeyCode.None then
			return
		end
		local now = waiting
		if not now then
			return
		end
		now.link:Disconnect()
		local key: string?, other: string? = nil, nil
		if not TAKEN[code.Name] then
			other = swap(name, code)
			key = code.Name
		end
		task.defer(function()
			waiting = nil -- only now, so that the pressed key does not run its action at once
		end)
		drawHints()
		if now.done then
			now.done(key, other)
		end
	end)
	waiting = { name = name, link = link, done = done }
end

-- { dash = { "Q", "ButtonB" } } : only what the player has changed. For PlayerData.
function Controls.saved(): { [string]: { string } }
	local list = {}
	for name, a in actions do
		if a.board.KeyCode.Name ~= a.first[1] or a.pad.KeyCode.Name ~= a.first[2] then
			list[name] = { a.board.KeyCode.Name, a.pad.KeyCode.Name }
		end
	end
	return list
end

function Controls.load(list: { [string]: { string } }?)
	for name, keys in list or {} do
		local a = actions[name]
		if a and type(keys) == "table" then
			for i, one in { a.board, a.pad } do
				local ok, code = pcall(function()
					return (Enum.KeyCode :: any)[keys[i]]
				end)
				if ok and code and not TAKEN[code.Name] then
					one.KeyCode = code
				end
			end
		end
	end
	drawHints()
end

function Controls.reset()
	for _, a in actions do
		a.board.KeyCode, a.pad.KeyCode = (Enum.KeyCode :: any)[a.first[1]], (Enum.KeyCode :: any)[a.first[2]]
	end
	drawHints()
end

function Controls.names(): { string }
	return table.clone(order)
end

-- For tests: presses an action as if the player did it.
function Controls.press(name: string, seconds: number?)
	local a = actions[name]
	if a then
		local finger = a.action:FindFirstChild("Script") :: InputBinding?
		if not finger then
			local made = Instance.new("InputBinding")
			made.Name, made.Type, made.Parent = "Script", Enum.InputBindingType.Scriptable, a.action
			finger = made
		end
		local one = finger :: InputBinding
		one:Fire(true)
		task.delay(seconds or 0.05, function()
			one:Fire(false)
		end)
	end
end

Controls.big = GuiService.ViewportDisplaySize ~= Enum.DisplaySize.Small
Controls.follow = Sums.follow
return Controls

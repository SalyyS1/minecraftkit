--!strict
-- @part interface-windows | windows one at a time, back button, questions, short messages, banners, countdown | needs interface-core, skin, interface-basic
--
--   UI.window{ name = "Shop", title = "Fish Stall", icon = "shop", body = function(body) … end }
--   UI.open("Shop")   UI.close("Shop")   UI.back()
--
-- Manners are built in. A window opens when the player asked for it: a button, a key, a prompt in the world. When code
-- opens one by itself in the first five minutes, nothing happens except a dot on its button and a line in the output.
-- Windows of a round (vote, result) and talks say so: UI.open("Vote", "round").

local GuiService = game:GetService("GuiService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Basic = require("./Basic")
local Drawn = require("./Drawn")
local Core = require("./Core")
local Icons = require("../Icons")
local Skins = require("./Skin")

local make, move = Core.make, Core.move

local Windows = {}

export type Window = {
	name: string,
	title: string,
	icon: string?,
	width: number?, -- units, 817; on small screens it takes what is there. A small window (a question, a few settings) has 492
	height: number?, -- 328
	grow: boolean?, -- for lists: up to a third higher where the screen has room, so that more of it is seen
	money: { key: string?, icon: string, value: number? }?, -- what the player owns, in the head beside the cross
	head: ((any) -> { GuiObject })?, -- other things for that place: a clock, "12 of 40"; it gets { text, ground }, the colours there
	body: (Frame) -> (), -- fills the window, called once, when it opens for the first time
	opened: (() -> ())?,
	closed: (() -> ())?,
	key: string?, -- opens and closes it on a keyboard
	fixed: boolean?, -- cannot be closed by the player: only for a vote with a clock
	bare: boolean?, -- a window that is a thing of the world: no frame, no title, no cross; body gets the whole free screen, draws its own
	-- way out (Windows.close(name)) and is asked again when the size of the screen changes. Drawn.board helps.
}

type Entry = { plan: Window, frame: Frame?, body: Frame?, units: Vector2? }

local WIDE, HIGH = 817, 328
local QUIET = 300 -- seconds after joining in which nothing opens by itself
local windows: { [string]: Entry } = {}
local open: { string } = {} -- the last one is seen
local joined, asked = os.clock(), -100
local waiting: (string) -> () = function() end

function Windows.reset()
	Core.busy("window", false)
	Core.busy("question", false)
	table.clear(windows)
	table.clear(open)
	joined, asked = os.clock(), -100
end

-- What to do when a window wanted to open by itself: the HUD puts a dot on its button.
function Windows.onWaiting(fn: (string) -> ())
	waiting = fn
end

-- The player just asked for something. Buttons and prompts call it.
function Windows.asked()
	asked = os.clock()
end

local function veil(): TextButton
	local layer = Core.layer("Windows")
	local old = layer:FindFirstChild("Overlay") :: TextButton?
	if old then
		return old
	end
	local new: TextButton = make("TextButton", {
		Name = "Overlay", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, 400, 1, 400), BackgroundColor3 = "veil",
		BackgroundTransparency = 1, Visible = false, Selectable = false, ZIndex = 0, Parent = layer,
	})
	new.Activated:Connect(function()
		Windows.back()
	end)
	return new
end

local function fit(entry: Entry)
	local frame, plan, units = entry.frame, entry.plan, Core.device.room
	if frame and plan.bare then
		frame.Size, frame.Position = UDim2.fromScale(1, 1), UDim2.fromScale(0.5, 0.5)
		if entry.body and entry.units ~= units then
			entry.units = units
			entry.body:ClearAllChildren()
			plan.body(entry.body)
		end
	elseif frame then
		local high = plan.height or HIGH
		if plan.grow then
			high = math.clamp(units.Y * 0.7, high, high * 1.32)
		end
		high = math.min(high, units.Y - 14)
		frame.Size = UDim2.fromOffset(math.min(plan.width or WIDE, units.X - 30), high)
		-- a large window on a phone hangs from the top, so that the lower rim keeps the most air
		frame.Position = if Core.device.small and high > 290 then UDim2.new(0.5, 0, 0, math.min(8, (units.Y - high) / 2) + high / 2) else UDim2.fromScale(0.5, 0.5)
	end
end

-- The order that every window of every style shares: the title at the upper left, what one owns and the cross at the upper right, the
-- content below with the same margin on all sides. The skin only says of what the window is made.
function Windows.furnish(frame: Frame, title: string, icon: string?, close: (() -> ())?, more: ((any) -> { GuiObject })?): Frame
	local look = Skins.now().window(frame, title, icon)
	local body = Core.box(nil, nil, { Name = "Content", Position = UDim2.fromOffset(Core.IN, Core.HEAD + 12), Size = UDim2.new(1, -2 * Core.IN, 1, -Core.HEAD - 12 - Core.IN), ZIndex = 3, Parent = frame })
	local list = if more then more(look.head) else {}
	if #list > 0 then
		Core.box(nil, Core.HEAD, { Name = "Head", ZIndex = 6, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, if close then -55 else -16, 0, -2), Size = UDim2.new(0, 300, 0, Core.HEAD), Parent = frame }, { Core.list("across", 12, "center", "end"), list })
	end
	if close then
		local cross = Basic.iconButton({ icon = "cross", kind = "plain", size = 40, reach = true, name = "Close", sound = "", press = close })
		cross.AnchorPoint, cross.Position, cross.ZIndex = Vector2.new(0.5, 0.5), UDim2.new(1, -26, 0, 26), 7
		cross.SelectionOrder = 100 -- the controller starts at the content, not at the cross
		cross.Parent = frame
	end
	return body
end

local function construct(entry: Entry): Frame
	local plan = entry.plan
	local frame: Frame = make("Frame", {
		Name = plan.name, AnchorPoint = Vector2.new(0.5, 0.5), BackgroundTransparency = 1, Visible = false, ZIndex = 2, SelectionGroup = true,
		SelectionBehaviorUp = Enum.SelectionBehavior.Stop, SelectionBehaviorDown = Enum.SelectionBehavior.Stop,
		SelectionBehaviorLeft = Enum.SelectionBehavior.Stop, SelectionBehaviorRight = Enum.SelectionBehavior.Stop,
		Parent = Core.layer("Windows"),
	}, { make("UIScale", {}) })
	entry.frame = frame
	fit(entry)
	if plan.bare then
		local body = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = frame })
		entry.body, entry.units = body, Core.device.units
		plan.body(body)
		return frame
	end
	-- clicks beside the buttons of a window must not reach the veil behind it
	make("TextButton", { Name = "Blocker", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Selectable = false, ZIndex = 0, Parent = frame })
	local body = Windows.furnish(frame, plan.title, plan.icon, if plan.fixed then nil else function()
		Windows.close(plan.name)
	end, function(ground)
		local list = if plan.head then plan.head(ground) else {}
		local money = plan.money
		if money then
			table.insert(list, Basic.counter({ icon = money.icon, key = money.key, value = money.value, name = "Money", size = 32, plain = ground.text, on = ground.ground }))
		end
		return list
	end)
	entry.body = body
	plan.body(body)
	return frame
end

local function show(name: string, fresh: boolean)
	local entry = windows[name]
	local frame = entry.frame or construct(entry)
	fit(entry)
	frame.Visible = true
	local shade = veil()
	shade.Visible = true
	move(shade, { BackgroundTransparency = Core.style.shape.veil or 0.45 }, "soft")
	Core.layer("Hud").Enabled = not Core.device.small
	Core.layer("Bar").Enabled = not Core.device.small
	Core.busy("window", true)
	if fresh then
		local enter = Core.scaleOf(frame)
		local rest = frame.Position
		local way = Core.style.motion.enter
		if not Core.device.calm then
			enter.Scale = if way == "grow" then 0.7 elseif way == "drop" then 0.86 else 0.97
			frame.Position = rest + UDim2.fromOffset(if way == "slide" then -60 else 0, if way == "drop" then -34 elseif way == "rise" then 26 else 0)
		end
		move(enter, { Scale = 1 }, "lively")
		move(frame, { Position = rest }, "lively")
	end
	if Core.device.input == "gamepad" then
		GuiService:Select(entry.body :: Frame)
	end
	if entry.plan.opened then
		task.spawn(entry.plan.opened)
	end
end

function Windows.window(plan: Window)
	windows[plan.name] = { plan = plan }
	local key = plan.key
	if key then
		UserInputService.InputBegan:Connect(function(input, taken)
			if not taken and input.KeyCode.Name == key and windows[plan.name] and windows[plan.name].plan == plan then
				Windows.asked()
				if Windows.current() == plan.name then
					Windows.close(plan.name)
				else
					Windows.open(plan.name)
				end
			end
		end)
	end
end

function Windows.names(): { string }
	local list = {}
	for name in windows do
		table.insert(list, name)
	end
	table.sort(list)
	return list
end

function Windows.current(): string?
	return open[#open]
end

-- by: leave it out when the player asked. "round" for a vote or a result, "talk" for a conversation.
function Windows.open(name: string, by: string?): boolean
	local entry = windows[name]
	if not entry then
		error(`There is no window "{name}". Known: {table.concat(Windows.names(), ", ")}.`, 2)
	end
	if Windows.current() == name then
		return true
	end
	if not by and os.clock() - asked > 1.5 and os.clock() - joined < QUIET then
		warn(`UI: "{name}" stayed closed. Nobody pressed anything, and this player came {math.floor(os.clock() - joined)} s ago. Its button got a dot.`)
		waiting(name)
		return false
	end
	local before = open[#open]
	if before then
		(windows[before].frame :: Frame).Visible = false
		local at = table.find(open, name)
		if at then
			table.remove(open, at)
		end
	end
	table.insert(open, name)
	Core.sound("open")
	show(name, true)
	return true
end

function Windows.close(name: string?)
	local which = name or open[#open]
	local at = which and table.find(open, which)
	if not which or not at then
		return
	end
	table.remove(open, at)
	local entry = windows[which];
	(entry.frame :: Frame).Visible = false
	Core.sound("close")
	if entry.plan.closed then
		task.spawn(entry.plan.closed)
	end
	if open[#open] then
		show(open[#open], false)
	else
		local shade = veil()
		shade.Visible, shade.BackgroundTransparency = false, 1
		Core.layer("Hud").Enabled = true
		Core.layer("Bar").Enabled = true
		Core.busy("window", false)
		GuiService.SelectedObject = nil
	end
end

-- The same everywhere: B on a controller, a tap beside the window, the cross.
function Windows.back()
	local entry = windows[open[#open] or ""]
	if entry and not entry.plan.fixed then
		Windows.close()
	end
end

--------------------------------------------------------------------------------------------------- questions

export type Ask = {
	title: string,
	first: string?, -- one line in large letters above the text: what the answer means
	text: string,
	yes: string?, -- the verb: "Sell it", not "Yes"
	no: string?,
	icon: string?, -- what it is about; or `thing`: { picture, model, icon }, the thing itself
	thing: any?,
	danger: boolean?, -- the yes takes something away: it turns red and must be held
	only: boolean?, -- there is no other way (no connection): one button, no cross
	done: ((boolean) -> ())?,
}

local pending: (boolean) -> () = function() end

function Windows.ask(o: Ask)
	pending(false) -- a question that is pushed away by another one is a no
	local layer = Core.layer("Ask")
	for _, old in layer:GetChildren() do
		if old:IsA("GuiObject") then
			old:Destroy()
		end
	end
	local before = GuiService.SelectedObject
	local shade = make("TextButton", { Name = "Overlay", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, 400, 1, 400), BackgroundColor3 = "veil", BackgroundTransparency = 0.4, Selectable = false, Parent = layer })
	local width = math.min(492, Core.device.room.X - 40)
	local side = 92
	-- how many lines the words will take is only known roughly, so the window is a little too high rather than too low
	local lines = math.clamp(math.ceil((utf8.len(o.text) or 0) * 8.6 / (width - 3 * Core.IN - side - 8)), 1, 5)
	local high = Core.HEAD + 12 + math.max(side + 8, (if o.first then 28 else 0) + lines * 21 + 8) + Core.GAP + 57 + Core.IN
	local frame = make("Frame", { Name = "Dialog", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(width, high), BackgroundTransparency = 1, SelectionGroup = true, Parent = layer }, { make("UIScale", {}) })
	make("TextButton", { Name = "Blocker", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Selectable = false, ZIndex = 0, Parent = frame })
	local answered = false
	local function answer(is: boolean)
		if not answered then
			answered = true
			pending = function() end
			Core.busy("question", false)
			shade:Destroy()
			frame:Destroy()
			GuiService.SelectedObject = before
			if o.done then
				o.done(is)
			end
		end
	end
	pending = answer
	local body = Windows.furnish(frame, o.title, o.icon, if o.only then nil else function()
		answer(false)
	end)
	local seat = Core.box(side, side, { Name = "Picture", Position = UDim2.fromOffset(2, 2), BackgroundColor3 = "portrait", BackgroundTransparency = 0, Parent = body })
	Skins.now().face(seat)
	Drawn.thing(seat, o.thing or { icon = o.icon or "question" }, 0, 0, side, { share = 0.66 })
	local words = Core.box(nil, nil, { Name = "Words", Position = UDim2.fromOffset(side + 16, 0), Size = UDim2.new(1, -side - 16, 1, -57 - Core.GAP), Parent = body }, {
		Core.list("down", 4, "start", "center"), if o.first then Basic.text(o.first, { name = "First", size = "lead", strong = true, wrap = true }) else nil, Basic.text(o.text, { name = "Text", size = "text", wrap = true }),
	})
	words.LayoutOrder = 1
	local wide = math.min(212, (width - 2 * Core.IN - Core.GAP) * 0.6)
	local yes = if o.danger
		then Basic.hold({ text = o.yes or "Yes", done = function() answer(true) end, width = wide, height = 57 })
		else Basic.button({ text = o.yes or "Yes", kind = "good", width = wide, height = 57, press = function() answer(true) end, name = "Yes" })
	yes.LayoutOrder = 2
	local no = if o.only then nil else Basic.button({ text = o.no or "No", kind = "plain", width = math.min(140, width - 2 * Core.IN - Core.GAP - wide), height = 57, press = function() answer(false) end, name = "No", order = 1 })
	Core.box(nil, 57, { Name = "Buttons", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Parent = body }, { Core.list("across", Core.GAP, "center", "end"), no, yes })
	Core.busy("question", true)
	shade.Activated:Connect(function()
		if not o.only then
			answer(false)
		end
	end)
	local enter = Core.scaleOf(frame)
	if not Core.device.calm then
		enter.Scale = 0.85
	end
	move(enter, { Scale = 1 }, "lively")
	if Core.device.input == "gamepad" then
		GuiService:Select(frame)
	end
end

-- The same, but waits for the answer.
function Windows.askAsync(o: Ask): boolean
	local thread, result = coroutine.running(), nil :: boolean?
	o.done = function(is: boolean)
		result = is
		if coroutine.status(thread) == "suspended" then
			task.spawn(thread, is)
		end
	end
	Windows.ask(o)
	if result == nil then
		return coroutine.yield() == true
	end
	return result == true
end

--------------------------------------------------------------------------------------------------- short messages

-- the colour lies on the sign alone; what the message says stands in its words
local TOAST = {
	info = { "soft", "info" }, good = { "good", "check" }, bad = { "bad", "alert" }, gain = { "gold", "star" },
} :: { [string]: { string } }
local shown: { { frame: Frame, words: string } } = {}

local function toastColumn(): Frame
	local layer = Core.layer("Notes")
	return layer:FindFirstChild("List") :: Frame?
		or make("Frame", { Name = "List", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 8), Size = UDim2.fromOffset(420, 150), Parent = layer }, { Core.list("down", 7, "center") })
end

-- One line, at most three at a time (two on a phone), gone after three seconds. kind: "info", "good", "bad", "gain" or the name of an icon.
function Windows.toast(words: string, kind: string?)
	local plan = TOAST[kind or "info"] or { "", kind :: string }
	for _, old in shown do
		if old.words == words then
			Core.pop(old.frame, 0.08) -- the same message again only nods
			return
		end
	end
	if #shown >= (if Core.device.small then 2 else 3) then
		local oldest = table.remove(shown, 1)
		if oldest then
			oldest.frame:Destroy()
		end
	end
	local frame: Frame = make("Frame", { Name = "Notification", Size = UDim2.fromOffset(0, 40), AutomaticSize = Enum.AutomaticSize.X })
	local look = Skins.now().banner(frame, Core.color("card"))
	local room = math.min(440, Core.device.units.X - 80)
	local label = Basic.text(words, { name = "Label", size = "text", strong = true, color = look.text, outline = look.outline })
	label.AutomaticSize, label.Size = Enum.AutomaticSize.X, UDim2.fromOffset(0, 38)
	Core.squeeze(label, room, Core.textSize("small"))
	local sign = if plan[1] ~= "" then Core.legible(plan[1], look.ground, 3.2) else nil
	make("Frame", { BackgroundTransparency = 1, Size = UDim2.new(0, 0, 1, 0), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 3, Parent = frame }, {
		Core.list("across", 9), Core.pad(0, 16, 0, 12), if sign then Icons.draw(plan[2], 22, sign, look.ground) else Basic.icon(plan[2], 24), label,
	})
	local column = toastColumn()
	local banner = Core.layer("Notes"):FindFirstChild("Banner") :: Frame?
	column.Position = UDim2.new(0.5, 0, 0, if banner then banner.Position.Y.Offset + banner.Size.Y.Offset / 2 + 10 else 8) -- below the big word
	frame.Parent = column
	Core.pop(frame, -0.2)
	local entry = { frame = frame, words = words }
	table.insert(shown, entry)
	task.delay(2.2 + #words * 0.03, function()
		local at = table.find(shown, entry)
		if at then
			table.remove(shown, at)
			frame:Destroy()
		end
	end)
end

export type Banner = { title: string, text: string?, kind: string?, seconds: number?, icon: string? }

-- One big word in the middle for the moments of a round. Nobody can press it and it blocks nothing.
function Windows.banner(o: Banner)
	local layer = Core.layer("Notes")
	local old = layer:FindFirstChild("Banner")
	if old then
		old:Destroy()
	end
	local frame = make("Frame", { Name = "Banner", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, math.floor(Core.device.units.Y * 0.27)), Size = UDim2.fromOffset(0, if o.text then 94 else 64), AutomaticSize = Enum.AutomaticSize.X, Parent = layer })
	local toasts = layer:FindFirstChild("List") :: Frame?
	if toasts then
		toasts.Position = UDim2.new(0.5, 0, 0, frame.Position.Y.Offset + frame.Size.Y.Offset / 2 + 10)
	end
	local look = Skins.now().banner(frame, Core.color("main"), true)
	make("Frame", { BackgroundTransparency = 1, Size = UDim2.new(0, 0, 1, 0), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 3, Parent = frame }, {
		Core.list("down", 0, "center", "center"), Core.pad(2, 40), make("UISizeConstraint", { MinSize = Vector2.new(260, 0) }),
		Basic.text(o.title, { voice = "title", size = "big", strong = true, color = look.text, outline = look.outline, align = "center" }),
		if o.text then Basic.text(o.text, { size = "lead", strong = true, color = look.text, outline = look.outline, align = "center" }) else nil,
	})
	Core.pop(frame, 0.5)
	task.delay(o.seconds or 2.4, function()
		frame:Destroy()
	end)
end

-- 3, 2, 1, go. ends is server time, so all players see the same number.
function Windows.countdown(ends: number, words: string?, done: (() -> ())?)
	local layer = Core.layer("Notes")
	local label = Basic.text("", { name = "Countdown", voice = "number", size = 84, color = "light", outline = "ink", align = "center", raw = true })
	label.AnchorPoint, label.Position, label.Parent = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.36), layer
	task.spawn(function()
		local last = -1
		while label.Parent do
			local left = math.ceil(ends - Workspace:GetServerTimeNow())
			if left <= 0 then
				break
			end
			if left ~= last and left <= 5 then
				last = left
				label.Text = tostring(left)
				label.TextColor3 = Core.color(if left <= 1 then "gold" else "light")
				Core.sound("tick")
				Core.pop(label, 0.6)
			end
			task.wait(0.05)
		end
		label.Text = words or "Go!"
		Core.sound("reward")
		Core.pop(label, 0.6)
		if done then
			task.spawn(done)
		end
		task.wait(0.8)
		label:Destroy()
	end)
end

--------------------------------------------------------------------------------------------------- once per player

function Windows.start()
	Windows.reset()
	Basic.onSay(function(words, kind)
		Windows.toast(words, kind)
	end)
	Core.onDevice(function(device)
		for _, entry in windows do
			fit(entry)
		end
		if device.input == "gamepad" and open[#open] then
			GuiService:Select(windows[open[#open]].frame :: Frame)
		end
	end)
	-- the frame that shows where the controller stands: light inside dark, so it is seen on every ground
	local players = game:GetService("Players")
	local gui = players.LocalPlayer:FindFirstChildOfClass("PlayerGui")
	if gui then
		gui.SelectionImageObject = make("Frame", { Name = "SelectionImage", Size = UDim2.new(1, 8, 1, 8), Position = UDim2.fromOffset(-4, -4), BackgroundTransparency = 1 }, {
			Core.corner(Core.style.shape.corner), Core.stroke("ink", 6), Core.stroke("light", 3.5), Core.stroke("ink", 1.5, "Inner"),
		})
	end
end

UserInputService.InputBegan:Connect(function(input, taken)
	if input.KeyCode == Enum.KeyCode.ButtonB and #open > 0 then
		Windows.back()
	elseif taken and (input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch) then
		Windows.asked() -- a press that a button took
	end
end)
ProximityPromptService.PromptTriggered:Connect(function(_, player)
	if player == game:GetService("Players").LocalPlayer then
		Windows.asked()
	end
end)

return Windows

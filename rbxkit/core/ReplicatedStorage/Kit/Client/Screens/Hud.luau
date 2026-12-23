--!strict
-- @part screens/hud | what is always on the screen: money, two to four buttons, one line that says what to do now, friends, a clock, bars | needs ui, layout, mydata
--
--   UI.hud{
--       money = { { key = "coins", icon = "coin", word = "coins" } },      -- the word is gone after two changes: then everybody knows it
--       buttons = { { name = "Shop", icon = "shop", key = "B" }, { name = "Bag", icon = "bag" } },
--       goal = { text = "Catch your first fish", icon = "fish", now = 0, of = 1 },
--   }
--   UI.goal{ text = "Sell it at the stall", icon = "shop" }     -- the next step, nil takes the line away
--   UI.dot("Bag", 3)                                            -- three new things; one dot at a time is enough
--   UI.fly("coin", shelf, "coins")                              -- a coin flies from a place in the world, on the screen or a button to its counter
--   UI.friends{ { name = "Mia", userId = 1, icon = "house", text = "Soup Tower" } }     -- up to five: face, name, what each one carries; nil takes them away
--
-- Answers: how much do I have, what do I do now, where are the others, and where do I press?
-- The line of the moment has at most six words and a picture. It changes when the thing is done and disappears for whoever knows it.
-- Everything stands where no thumb and no button of Roblox is: money and buttons left above the stick, the goal in the row
-- of the top bar. More than four buttons are refused: put the rest behind one of them.

local Basic = require("../Interface/Basic")
local Board = require("./Board")
local Core = require("../Interface/Core")
local Layout = require("../Interface/Layout")
local Skins = require("../Interface/Skin")
local Windows = require("../Interface/Windows")

local make = Core.make

local Hud = {}

export type Money = { key: string?, icon: string, value: number?, add: (() -> ())?, name: string?, word: string? }
export type Door = { name: string, icon: string, text: string?, kind: string?, key: string?, press: (() -> ())? }
export type Friend = { name: string, userId: number?, who: any?, icon: string?, text: string?, far: boolean? }
export type Goal = { text: string, icon: string?, now: number?, of: number?, press: (() -> ())? }
export type Meter = { name: string, icon: string, color: any, value: number?, key: string?, most: number? }
export type Plan = { money: { Money }?, buttons: { Door }?, goal: Goal?, bars: { Meter }?, timer: Basic.Timer? }

local doors: { [string]: TextButton } = {}
local dotted: { string } = {}
local counters: { [string]: GuiObject } = {}
local meters: { [string]: Frame } = {}
local shown: Plan? = nil
local others: { Friend }? = nil

-- Health and breath lie on one plate, so they are read over snow and over a dark wood alike.
local function barPlate(bars: { GuiObject }): Frame
	local plate = make("Frame", { Name = "Bars", Size = UDim2.fromOffset(168, #bars * 26 + 6) })
	Skins.now().plate(plate)
	Core.box(150, nil, { Name = "Rows", Position = UDim2.fromOffset(9, 3), ZIndex = 3, Parent = plate }, { Core.list("down", 0, "start"), bars })
	return plate
end

local function paintDots()
	-- the oldest wish is shown, the others wait their turn
	for name, button in doors do
		Basic.badge(button, false)
		local mine = (button :: any):GetAttribute("Dot")
		if dotted[1] == name and mine then
			Basic.badge(button, mine)
		end
	end
end

function Hud.dot(name: string, what: any)
	local button = doors[name]
	if not button then
		return
	end
	local at = table.find(dotted, name)
	if what and what ~= 0 then
		(button :: any):SetAttribute("Dot", if type(what) == "number" then what else "!")
		if not at then
			table.insert(dotted, name)
		end
	else
		(button :: any):SetAttribute("Dot", nil)
		if at then
			table.remove(dotted, at)
		end
	end
	paintDots()
end

function Hud.goal(goal: Goal?)
	local layer = Core.layer("Bar")
	local old = layer:FindFirstChild("Goal")
	if old then
		old:Destroy()
	end
	if not goal then
		return
	end
	local g = goal :: Goal
	if #string.split(g.text, " ") > 7 then
		warn(`[Hud] "{g.text}" is long for a line that is read while running: six words are enough.`)
	end
	local frame = make(if g.press then "TextButton" else "Frame", {
		Name = "Goal", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 9), Size = UDim2.fromOffset(0, 40), AutomaticSize = Enum.AutomaticSize.X, Parent = layer,
	})
	local press = g.press
	if press then
		(frame :: TextButton).Activated:Connect(function()
			press()
		end)
	end
	local look = Skins.now().plate(frame)
	local counted = g.of and g.of > 1
	local label = Basic.text(g.text, { name = "Label", size = "text", strong = true, color = look.text, outline = look.outline })
	make("Frame", { BackgroundTransparency = 1, Size = UDim2.new(0, 0, 1, 0), AutomaticSize = Enum.AutomaticSize.X, Parent = frame }, {
		Core.list("across", 9), Core.pad(0, 16, 0, 11),
		if g.icon then Basic.icon(g.icon, 26, look.a, look.b) else nil,
		label,
		if counted then Basic.text(`{g.now or 0}/{g.of}`, { name = "Progress", voice = "number", size = "text", color = look.text, outline = look.outline, raw = true }) else nil,
		if counted then Basic.bar({ value = (g.now or 0) / (g.of :: number), width = 62, height = 10, color = if look.a then look.b else nil }) else nil,
	})
	-- in the middle of the glass, or right of the buttons of Roblox when it would reach them; a line that is too long gets smaller, then ends in dots
	local whole = layer.AbsoluteSize.X / Core.device.scale
	local free = if Core.device.input == "touch" or Core.device.small then 172 / Core.device.scale + 10 else 172 / Core.device.scale
	label.AutomaticSize, label.Size = Enum.AutomaticSize.X, UDim2.fromOffset(0, 40)
	Core.squeeze(label, whole - free - 14 - 50 - (if counted then 110 else 0), Core.textSize("small"))
	local function place()
		local wide = frame.AbsoluteSize.X / Core.device.scale
		local middle = whole / 2
		frame.Position = UDim2.new(0, math.max(middle, free + wide / 2), 0, 9)
	end
	frame:GetPropertyChangedSignal("AbsoluteSize"):Connect(place)
	place()
	Core.pop(frame, 0.12)
end

-- One value of the HUD that no key of MyData drives: UI.money("coins", 120) or UI.meter("Health", 0.4)
function Hud.money(name: string, value: number)
	local counter = counters[name]
	if counter then
		Core.set(counter, value)
	end
end
function Hud.meter(name: string, value: any)
	local meter = meters[name]
	if meter then
		Core.set(meter, value)
	end
end
function Hud.counter(name: string): GuiObject?
	return counters[name]
end

function Hud.show(plan: Plan)
	shown = plan
	-- on a phone the lower left belongs to the thumb: money stands side by side, and the buttons are as large as a finger
	local phone = Core.device.small and Core.device.input == "touch"
	local side = if phone then Core.finger() else 62
	local layer = Core.layer("Hud")
	for _, old in layer:GetChildren() do
		if old:IsA("GuiObject") then
			old:Destroy()
		end
	end
	table.clear(doors)
	table.clear(dotted)
	table.clear(counters)
	table.clear(meters)

	local money = {}
	for i, m in plan.money or {} do
		local name = m.name or m.key or m.icon
		local shownAs = name:gsub("^%l", string.upper)
		counters[name] = Basic.counter({ icon = m.icon, key = m.key, value = m.value, add = m.add, name = shownAs, order = i, size = if phone then 36 else 40, word = m.word })
		table.insert(money, counters[name])
	end
	local buttons = {}
	assert(#(plan.buttons or {}) <= 4, "UI.hud: at most four buttons. Put the rest behind one of them.")
	for i, door in plan.buttons or {} do
		doors[door.name] = Basic.iconButton({
			size = side, icon = door.icon, text = door.text or door.name, kind = door.kind or "plain", key = door.key, name = door.name, order = i,
			sound = "press", press = door.press or function()
				Windows.asked()
				Hud.dot(door.name, false)
				Windows.open(door.name)
			end,
		})
		table.insert(buttons, doors[door.name])
	end
	local bars = {}
	for i, b in plan.bars or {} do
		local most = b.most or 100
		local bar = Basic.bar({ icon = b.icon, color = b.color, value = b.value or 1, width = 132, height = 16, name = b.name })
		bar.LayoutOrder = i
		meters[b.name] = bar
		table.insert(bars, Core.box(150, 26, { Name = b.name .. "Row", LayoutOrder = i }, { bar }))
		bar.Position, bar.Size = UDim2.fromOffset(16, 7), UDim2.fromOffset(130, 12)
		if b.key then
			Core.follow(b.key :: string, function(now)
				Core.set(bar, (now or 0) / most)
			end, bar)
		end
	end
	local rows = math.ceil(#buttons / 2)
	-- On a monitor the buttons stand at the left edge half way up, near the middle of the view, as players know it from other
	-- games. On a phone they belong above the thumb, directly below the money.
	local group = if #buttons > 0 then Core.box(2 * side + 12, rows * (side + 8), { Name = "Buttons" }, {
		make("UIGridLayout", { CellSize = UDim2.fromOffset(side, side), CellPadding = UDim2.fromOffset(if phone then 6 else 10, if phone then 6 else 10), FillDirectionMaxCells = 2 }), buttons,
	}) else nil
	if group and not phone then
		group.AnchorPoint, group.Position, group.Parent = Vector2.new(0, 0.5), UDim2.new(0, 14, 0.46, 0), layer
	end
	Core.box(170, nil, { Name = "LeftPanel", Position = UDim2.fromOffset(12, if phone then 2 else 6), Size = UDim2.new(0, 170, 1, -6), Parent = layer }, {
		Core.list("down", if phone then 6 else 8, "start"),
		make("Frame", { Name = "Money", BackgroundTransparency = 1, Size = UDim2.fromOffset(0, if phone then 36 else 0), AutomaticSize = if phone then Enum.AutomaticSize.X else Enum.AutomaticSize.XY }, { Core.list(if phone then "across" else "down", 7, if phone then "center" else "start"), money }),
		if #bars > 0 then barPlate(bars) else nil,
		if phone then group else nil,
	})
	Hud.goal(plan.goal)
	local old = Core.layer("Bar"):FindFirstChild("Timer")
	if old then
		old:Destroy()
	end
	if plan.timer then
		local timer = Basic.timer(plan.timer)
		-- in the row of the top bar, or below the goal when there is one
		timer.AnchorPoint, timer.Position = Vector2.new(0.5, 0), UDim2.new(0.5, 0, 0, if plan.goal then 2 else 9)
		timer.Parent = if plan.goal then layer else Core.layer("Bar")
	end
end

-- Something that was won flies to its counter: the eye sees where the number comes from. from: a GuiObject, a place on the screen (Vector2,
-- pixels) or in the world (Vector3, BasePart). The value itself comes from the save, as always.
function Hud.fly(icon: string, from: any, to: string, many: number?)
	local target = counters[to]
	local layer = Core.layer("Notes")
	if not target or Core.device.calm then
		return
	end
	local spot: Vector2? = nil
	if typeof(from) == "Vector2" then
		spot = from
	elseif typeof(from) == "Instance" and from:IsA("GuiObject") then
		spot = from.AbsolutePosition + from.AbsoluteSize / 2
	else
		local place = if typeof(from) == "Vector3" then from elseif typeof(from) == "Instance" and from:IsA("BasePart") then from.Position else nil
		local camera = workspace.CurrentCamera
		if place and camera then
			local seen, inside = camera:WorldToScreenPoint(place)
			spot = if inside then Vector2.new(seen.X, seen.Y) else nil
		end
	end
	if not spot then
		return
	end
	local scale = Core.device.scale
	local goal = (target.AbsolutePosition + Vector2.new(target.AbsoluteSize.Y / 2, target.AbsoluteSize.Y / 2) - layer.AbsolutePosition) / scale
	local start = (spot - layer.AbsolutePosition) / scale
	for i = 1, math.clamp(many or 1, 1, 6) do
		task.delay((i - 1) * 0.06, function()
			local one = Basic.icon(icon, 26)
			one.Name, one.AnchorPoint, one.Position, one.ZIndex, one.Parent = "Flying", Vector2.new(0.5, 0.5), UDim2.fromOffset(start.X, start.Y), 9, layer
			local begun, long = os.clock(), 0.5
			local link: RBXScriptConnection
			link = game:GetService("RunService").RenderStepped:Connect(function()
				local t = math.min(1, (os.clock() - begun) / long)
				local k = t * t * (3 - 2 * t)
				-- up first, then over: a throw and no straight line
				one.Position = UDim2.fromOffset(start.X + (goal.X - start.X) * k, start.Y + (goal.Y - start.Y) * k - math.sin(t * math.pi) * 46)
				if t >= 1 then
					link:Disconnect()
					one:Destroy()
					Core.pop(target, 0.12)
				end
			end)
		end)
	end
end

-- The others at the right edge: face, name, and what each of them carries. The list of players that Roblox shows there makes room.
function Hud.friends(list: { Friend }?)
	local layer = Core.layer("Hud")
	local old = layer:FindFirstChild("Friends")
	if old then
		old:Destroy()
	end
	others = list
	pcall(function()
		game:GetService("StarterGui"):SetCoreGuiEnabled(Enum.CoreGuiType.PlayerList, list == nil)
	end)
	if not list or #list == 0 then
		return
	end
	local small = Core.device.small
	local high, wide = if small then 32 else 38, if small then 146 else 170
	local column = Core.box(wide, nil, { Name = "Friends", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -14, 0, 6), Size = UDim2.new(0, wide, 0, 5 * (high + 6)), Parent = layer }, { Core.list("down", 6, "end") })
	for i = 1, math.min(5, #list) do
		local friend = list[i]
		local plate = make("Frame", { Name = friend.name, Size = UDim2.fromOffset(wide, high), LayoutOrder = i, Parent = column })
		local look = Skins.now().plate(plate)
		local face = if friend.who then Layout.picture(plate, { id = "face", name = "", who = friend.who }, 0, 0, high - 8) else Board.face(friend.userId, high - 8)
		face.Position, face.ZIndex, face.Parent = UDim2.fromOffset(4, 4), 3, plate
		local room = wide - high - 4 - (if friend.icon then high else 8)
		local name = Basic.text(friend.name, { name = "PlayerName", size = "small", strong = true, color = look.text, outline = look.outline, raw = true })
		name.AutomaticSize, name.TextTruncate, name.Position, name.Size, name.ZIndex, name.Parent = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.fromOffset(high + 3, 0), UDim2.fromOffset(room, high), 3, plate
		if friend.icon then
			local carried = Basic.icon(friend.icon, high - 10, look.a, look.b)
			carried.AnchorPoint, carried.Position, carried.ZIndex, carried.Parent = Vector2.new(1, 0.5), UDim2.new(1, -7, 0.5, 0), 3, plate
			if friend.text then
				Basic.tip(plate, `{friend.name}: {friend.text}`)
			end
		end
	end
end

function Hud.start()
	others = nil
	Windows.onWaiting(function(name)
		Hud.dot(name, true)
	end)
	shown = nil
	local kind = ""
	Core.onDevice(function(device)
		local now = `{device.small}{device.input == "touch"}`
		if now ~= kind and shown then -- a turned tablet, a controller plugged in: same HUD, other places
			local dots = {}
			for name, button in doors do
				dots[name] = button:GetAttribute("Dot")
			end
			Hud.show(shown :: Plan)
			for name, what in dots do
				Hud.dot(name, what)
			end
			if others then
				Hud.friends(others)
			end
		end
		kind = now
	end)
end

return Hud

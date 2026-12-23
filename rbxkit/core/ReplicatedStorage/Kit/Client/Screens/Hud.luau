--!strict
-- @part screens/hud | what is always on the screen: money, two to four buttons, one goal line, a clock, bars | needs ui, mydata
--
--   UI.hud{
--       money = { { key = "coins", icon = "coin" } },
--       buttons = { { name = "Shop", icon = "shop", key = "B" }, { name = "Bag", icon = "bag" } },
--       goal = { text = "Catch your first fish", icon = "fish", now = 0, of = 1 },
--   }
--   UI.goal{ text = "Sell it at the stall", icon = "shop" }     -- the next step, nil takes the line away
--   UI.dot("Bag", 3)                                            -- three new things; one dot at a time is enough
--
-- Answers: how much do I have, what is my next step, and where do I press?
-- Everything stands where no thumb and no button of Roblox is: money and buttons left above the stick, the goal in the row
-- of the top bar. More than four buttons are refused: put the rest behind one of them.

local Basic = require("../Interface/Basic")
local Core = require("../Interface/Core")
local Skins = require("../Interface/Skin")
local Windows = require("../Interface/Windows")

local make = Core.make

local Hud = {}

export type Money = { key: string?, icon: string, value: number?, add: (() -> ())?, name: string? }
export type Door = { name: string, icon: string, text: string?, kind: string?, key: string?, press: (() -> ())? }
export type Goal = { text: string, icon: string?, now: number?, of: number?, press: (() -> ())? }
export type Meter = { name: string, icon: string, color: any, value: number?, key: string?, most: number? }
export type Plan = { money: { Money }?, buttons: { Door }?, goal: Goal?, bars: { Meter }?, timer: Basic.Timer? }

local doors: { [string]: TextButton } = {}
local dotted: { string } = {}
local counters: { [string]: GuiObject } = {}
local meters: { [string]: Frame } = {}
local shown: Plan? = nil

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
	local frame = make(if g.press then "TextButton" else "Frame", {
		Name = "Goal", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 9), Size = UDim2.fromOffset(0, 42), AutomaticSize = Enum.AutomaticSize.X, Parent = layer,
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
		if g.icon then Basic.icon(g.icon, 24, look.text, look.text:Lerp(Core.color("dark"), 0.5)) else nil,
		label,
		if counted then Basic.text(`{g.now or 0}/{g.of}`, { name = "Progress", voice = "number", size = "text", color = look.text, outline = look.outline, raw = true }) else nil,
		if counted then Basic.bar({ value = (g.now or 0) / (g.of :: number), width = 62, height = 12, color = "good" }) else nil,
	})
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
	local side = if phone then Core.finger() else 52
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
		counters[name] = Basic.counter({ icon = m.icon, key = m.key, value = m.value, add = m.add, name = shownAs, order = i, size = if phone then 34 else 38 })
		table.insert(money, counters[name])
	end
	local buttons = {}
	assert(#(plan.buttons or {}) <= 4, "UI.hud: at most four buttons. Put the rest behind one of them.")
	for i, door in plan.buttons or {} do
		doors[door.name] = Basic.iconButton({
			size = side, icon = door.icon, text = door.text or door.name, kind = door.kind or Core.style.hud and Core.style.hud.buttons and Core.style.hud.buttons[i] or "main", key = door.key, name = door.name, order = i,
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
		table.insert(bars, Core.box(150, 24, { Name = b.name .. "Row" }, { bar }))
		bar.Position = UDim2.fromOffset(14, 4)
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
		make("Frame", { Name = "Money", BackgroundTransparency = 1, Size = UDim2.fromOffset(0, if phone then 34 else 0), AutomaticSize = if phone then Enum.AutomaticSize.X else Enum.AutomaticSize.XY }, { Core.list(if phone then "across" else "down", 7, if phone then "center" else "start"), money }),
		if #bars > 0 then make("Frame", { Name = "Bars", BackgroundTransparency = 1, AutomaticSize = Enum.AutomaticSize.XY }, { Core.list("down", 3, "start"), bars }) else nil,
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

function Hud.start()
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
		end
		kind = now
	end)
end

return Hud

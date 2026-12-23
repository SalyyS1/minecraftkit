--!strict
-- @part interface-basic | words, buttons, badges, bars, counters, timers, sliders, switches, search, hotbar, tabs | needs interface-core, skin, icons
--
-- Every function takes one table and returns the finished object. What can change later is changed with UI.set:
--   local buy = UI.button{ text = "Buy", icon = "coin", kind = "good", press = function() … end }
--   UI.set(buy, { text = "Sold out", enabled = false, why = "You own it already" })
-- Sizes are design units (see interface-core). Buttons are never lower than 44 units.
-- These parts know nothing about the game: what a press means is told by the caller.

local GuiService = game:GetService("GuiService")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Core = require("./Core")
local Icons = require("../Icons")
local Skins = require("./Skin")

local make, move = Core.make, Core.move

local Basic = {}

--------------------------------------------------------------------------------------------------- words

export type Words = {
	size: any?, -- small (notes), text (sentences), lead (names, numbers, buttons), title, big (the one number of a result) or a number
	color: any?,
	on: any?, -- the ground below: the colour gives way until it can be read there
	voice: string?, -- "text", "title", "number", "button"
	strong: boolean?,
	align: string?, -- "left", "center", "right"
	wrap: boolean?, -- as wide as the parent, as high as the words need
	lines: number?, -- with wrap: at most so many lines, then dots
	width: number?,
	height: number?, -- with width and height the words shrink until they fit
	outline: any?, -- a colour: a line around the letters, for words over the world
	least: any?, -- smallest size when shrinking: "small" when missing. Below that nobody reads; then the words end in dots
	rich: boolean?,
	name: string?,
	raw: boolean?, -- names of players and numbers: never translate
	props: Core.Props?,
}

function Basic.text(words: string, options: Words?): TextLabel
	local o: Words = options or {}
	local voice = o.voice or "text"
	local plan = (Core.style.fonts :: any)[voice]
	local size = Core.textSize(o.size, voice)
	local label = make("TextLabel", {
		Name = o.name or "TextLabel", Text = if plan.upper then words:upper() else words, RichText = o.rich or false,
		FontFace = Core.font(voice, o.strong), TextSize = size, TextColor3 = if o.on then Core.legible(o.color or "text", o.on) else o.color or "text",
		TextXAlignment = if o.align == "center" then Enum.TextXAlignment.Center elseif o.align == "right" then Enum.TextXAlignment.Right else Enum.TextXAlignment.Left,
		AutoLocalize = not o.raw,
	})
	if o.wrap then
		label.TextWrapped = true
		label.Size = UDim2.new(if o.width then 0 else 1, o.width or 0, 0, 0)
		label.AutomaticSize = Enum.AutomaticSize.Y
		label.TextYAlignment = Enum.TextYAlignment.Top
		if o.lines then
			label.TextTruncate = Enum.TextTruncate.AtEnd
			Core.make("UISizeConstraint", { MaxSize = Vector2.new(math.huge, o.lines * size + 1), Parent = label })
		end
	elseif o.height then
		label.Size = UDim2.new(if o.width then 0 else 1, o.width or 0, 0, o.height)
		label.TextScaled = true
		label.TextTruncate = Enum.TextTruncate.AtEnd -- what does not fit even in the smallest letters ends in dots, never in the middle of nothing
		Core.fitted(if type(o.least) == "number" then o.least else math.min(size, Core.textSize(o.least or "small", voice)), size).Parent = label
	else
		label.AutomaticSize = Enum.AutomaticSize.XY
	end
	if o.outline then
		Core.outline(o.outline, math.clamp(size / 9, 1.5, 4)).Parent = label
	end
	for key, value in o.props or {} do
		(label :: any)[key] = value
	end
	return Core.settable(label, function(now: any)
		label.Text = if plan.upper then tostring(now):upper() else tostring(now)
	end)
end
local text = Basic.text

-- In the two colours of the style, or in the colour of the thing itself (a coin is gold), or in the colours you name.
function Basic.icon(name: string, size: number?, a: any?, b: any?): Frame
	local plan, px = Core.style.icons, size or 24
	local own = Icons.own[name]
	local first = Core.color(a or own or plan.a)
	local second = if b then Core.color(b) elseif own and not a then first:Lerp(Core.color("ink"), 0.4) else Core.color(plan.b)
	return Icons.draw(name, px, first, second, if plan.line and px >= 20 then Core.color(plan.line) else nil, plan.wide)
end

-- The picture of a thing on a card. locked: grey, as long as the player cannot have it.
function Basic.picture(name: string, size: number, a: any?, b: any?, locked: boolean?): Frame
	local plan = Core.style.icons
	if locked then
		local icon = Basic.icon(name, size, "soft", "line")
		if icon:IsA("ImageLabel") then
			icon.ImageColor3 = Core.color("ink") -- a picture turns into its shadow
		end
		return icon
	end
	return Basic.icon(name, size, a, b)
end

-- An icon on a coloured ground: the colour of the words, and that colour half way to the ground.
local function iconOn(name: string, size: number, front: Color3, ground: Color3): Frame
	local plan, own = Core.style.icons, Icons.own[name]
	if own and (plan.line or Core.contrast(Core.color(own), ground) > 1.9) then
		return Basic.icon(name, size)
	end
	return Icons.draw(name, size, front, front:Lerp(ground, 0.5), if plan.line and size >= 20 then Core.color(plan.line) else nil, plan.wide)
end
Basic.iconOn = iconOn

--------------------------------------------------------------------------------------------------- buttons

export type Button = {
	text: string?,
	icon: string?,
	kind: string?, -- "good": the one thing to do now, one on a screen; "plain": everything else; "bad": something is lost; "robux": real money
	price: { icon: string?, text: string }?, -- behind the words: "Buy (coin) 120"
	press: (() -> ())?,
	width: number?, -- 150 when missing; 0 is as wide as the parent
	height: number?, -- 46
	size: any?, -- of the words
	name: string?,
	enabled: boolean?, -- off: flat, and its words are the reason: "316 more coins", not "Buy"
	why: string?, -- said when somebody presses it while it is off
	sound: string?, -- the moment that is heard, "press" when missing; "" is silent
	order: number?,
	slim: boolean?, -- looks lower than it is: a quiet button in the head of a window, still as high as a finger
}

local KINDS = { main = "good", good = "good", bad = "bad", plain = "plain", robux = "robux" } :: { [string]: string }

-- Pointer, finger, key and controller all end in the same three states.
local function feel(base: GuiButton, look: any)
	local function see()
		local state = base.GuiState
		look.down(state == Enum.GuiState.Press)
		look.over(state == Enum.GuiState.Hover or GuiService.SelectedObject == base)
	end
	base:GetPropertyChangedSignal("GuiState"):Connect(see)
	base.SelectionGained:Connect(see)
	base.SelectionLost:Connect(see)
end

local say: (string, string?) -> () = function() end
function Basic.onSay(fn: (string, string?) -> ())
	say = fn
end

-- The same short message that a button gives which is off.
function Basic.tell(words: string, kind: string?)
	say(words, kind)
end

function Basic.shake(object: GuiObject)
	if Core.device.calm then
		return
	end
	local s = Core.scaleOf(object)
	s.Scale = 0.93
	move(s, { Scale = 1 }, "lively")
end

-- For pictures and tests: as if a finger had pressed this button.
local taps: { [Instance]: () -> () } = setmetatable({}, { __mode = "k" }) :: any
function Basic.tap(button: Instance)
	local tap = taps[button]
	if tap then
		tap()
	end
end

-- Points at a button without pressing it: it hops, or says why it is off.
local hints: { [Instance]: () -> () } = setmetatable({}, { __mode = "k" }) :: any
function Basic.hint(button: Instance)
	local hint = hints[button]
	if hint then
		hint()
	end
end

-- look.down(is) and look.over(is) show the states; o: press, enabled, why, sound. Drawn buttons use it too.
function Basic.pressable(base: GuiButton, look: any, o: any)
	local on, why, last = o.enabled ~= false, o.why, 0
	feel(base, look)
	local function tap()
		if os.clock() - last < 0.2 then
			return -- two taps of one finger are one press
		end
		last = os.clock()
		if not on then
			Core.sound("deny")
			Basic.shake(base)
			if why then
				say(why, "bad")
			end
			return
		end
		if o.sound ~= "" then
			Core.sound(o.sound or "press")
		end
		local press = o.press :: (() -> ())?
		if press then
			press()
		end
	end
	base.Activated:Connect(tap)
	taps[base] = tap
	hints[base] = function()
		if on then
			Core.pop(base, 0.08)
		else
			tap()
		end
	end
	return function(enabled: boolean?, reason: string?)
		if enabled ~= nil then
			on = enabled
		end
		why = reason or why
		return on
	end
end
local pressable = Basic.pressable

function Basic.button(o: Button): TextButton
	local height = math.max(Core.least(), o.height or 46)
	local wide = o.width == 0
	local base = make("TextButton", {
		Name = o.name or o.text or o.icon or "Button", BackgroundTransparency = 1, LayoutOrder = o.order or 0,
		Size = if wide then UDim2.new(1, 0, 0, height) else UDim2.fromOffset(o.width or 150, height),
	})
	local color = Core.color(KINDS[o.kind or "main"] or o.kind)
	local body: any = base
	if o.slim then
		body = Core.box(nil, nil, { Name = "Visual", AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromScale(0, 0.5), Size = UDim2.new(1, 0, 0, 40), Parent = base })
		height = 40
	end
	local look = Skins.now().button(body, color, height)
	local row, picture = look.content, math.min(26, math.floor(height * 0.5))
	Core.list("across", Core.GAP, "center", "center").Parent = row
	Core.pad(0, 8).Parent = row
	local price: Frame? = nil
	local label: TextLabel?, icon: Frame?, drawn: string? = nil, nil, nil
	local off = o.enabled == false
	local function fill(now: any)
		local front = if off then look.offText or Core.legible("soft", "off") else look.text
		if now.price ~= nil or now.enabled ~= nil then
			o.price = if now.price ~= nil then now.price or nil else o.price
			if price then
				price:Destroy()
				price = nil
			end
			local sum = o.price
			if sum and not off then
				local new = make("Frame", { Name = "Price", BackgroundTransparency = 1, Size = UDim2.fromOffset(0, height - 16), AutomaticSize = Enum.AutomaticSize.X, LayoutOrder = 3 }, {
					Core.list("across", 5, "center"), if sum.icon then iconOn(sum.icon, 22, front, color) else nil, text(sum.text, { name = "Sum", voice = "number", size = "lead", color = front, outline = look.outline, raw = true }),
				})
				new.Parent, price = row, new
			end
		end
		if now.icon ~= nil or now.enabled ~= nil then
			drawn = if now.icon == nil then drawn else now.icon or nil
			if icon then
				icon:Destroy()
			end
			icon = if not drawn then nil elseif off then Icons.draw(drawn, math.floor(picture * 0.8), front, front:Lerp(Core.color("off"), 0.5)) else iconOn(drawn, picture, front, color)
			if icon then
				icon.LayoutOrder = 1
				icon.Parent = row
			end
		end
		if now.text ~= nil and not label then
			local new = text("", { name = "Label", voice = "button", size = o.size or "lead", color = front, align = "center", outline = look.outline })
			new.AutomaticSize, new.Size, new.LayoutOrder = Enum.AutomaticSize.X, UDim2.fromOffset(0, height - 16), 2
			new.Parent = row
			label = new
			-- the words keep clear of the edges, whatever stands beside them and however wide the button becomes
			local function room(): number
				local unit = new.AbsoluteSize.Y / math.max(1, new.Size.Y.Offset)
				local whole = if wide and unit > 0 then base.AbsoluteSize.X / unit else o.width or 150
				return whole - 24 - (if icon then picture + 8 else 0) - (if price and unit > 0 then price.AbsoluteSize.X / unit + 8 else 0)
			end
			Core.squeeze(new, room, Core.textSize("small", "button"))
			if wide then
				base:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
					Core.tight(new)
				end)
			end
		end
		if label then
			Core.tight(label)
			label.TextColor3 = front
			local line = label:FindFirstChildOfClass("UIStroke")
			if line then
				line.Enabled = not off
			end
			if now.text ~= nil then
				Core.set(label, now.text)
			end
		end
	end
	fill({ text = o.text, icon = o.icon or false, price = o.price or false })
	local switch = pressable(base, look, o)
	local function set(now: any)
		if type(now) == "string" then
			now = { text = now }
		end
		if now.kind then
			color = Core.color(KINDS[now.kind] or now.kind)
		end
		off = not switch(now.enabled, now.why)
		fill(now)
		look.paint(if off then Core.color("off") else color, off)
	end
	if off then
		look.paint(Core.color("off"), true)
	end
	return Core.settable(base, set)
end

export type IconButton = {
	icon: string,
	text: string?, -- one word below the picture
	kind: string?,
	press: (() -> ())?,
	size: number?, -- 52; never under 44 without reach
	reach: boolean?, -- a small picture that a whole finger still finds: the button is larger than what is seen
	key: string?, -- shown and heard on a keyboard, for example "B"
	name: string?,
	order: number?,
	sound: string?,
}

-- The square buttons of the HUD, the cross of a window. UI.badge puts a dot on them.
function Basic.iconButton(o: IconButton): TextButton
	local size = if o.reach then o.size or 40 else math.max(44, o.size or 52)
	local whole = if o.reach then math.max(size, Core.finger()) else math.max(size, Core.least())
	local base = make("TextButton", {
		Name = o.name or o.text or o.icon, BackgroundTransparency = 1, Size = UDim2.fromOffset(whole, whole), LayoutOrder = o.order or 0,
	})
	local color = Core.color(KINDS[o.kind or "main"] or o.kind)
	local seen = if whole > size then Core.box(size, size, { Name = "Visual", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Parent = base }) else base
	local look = Skins.now().round(seen, color, size)
	-- the word stands inside the plate below the picture (look.whole), or on a tag that hangs at its lower edge
	local px = math.floor(size * (if o.text and look.whole then 0.5 elseif o.text then 0.52 else 0.46))
	local icon = if look.a then Basic.icon(o.icon, px, look.a, look.b) elseif o.text then Basic.icon(o.icon, px) else iconOn(o.icon, px, look.text, look.ground or color)
	icon.AnchorPoint = Vector2.new(0.5, 0.5)
	icon.Position = UDim2.new(0.5, 0, 0.5, if o.text then -math.floor(size * (if look.whole then 0.13 else 0.07)) else 0)
	icon.Parent = look.content
	if o.text then
		local tag = look.tag
		local label = text(o.text, { name = "Label", voice = "button", size = "small", color = look.label or look.text, align = "center", outline = look.outline })
		label.AutomaticSize, label.Size, label.ZIndex = Enum.AutomaticSize.None, UDim2.fromOffset(size - 8, 18), 5
		label.TextTruncate = Enum.TextTruncate.AtEnd
		label.AnchorPoint, label.Position = Vector2.new(0.5, 1), UDim2.new(0.5, 0, 1, if tag then 1 else -math.floor(size * 0.07))
		if tag then
			label.AutomaticSize, label.Size, label.BackgroundColor3, label.BackgroundTransparency, label.TextTruncate = Enum.AutomaticSize.X, UDim2.fromOffset(0, 18), tag, 0, Enum.TextTruncate.None
			Core.corner(4).Parent = label
			Core.pad(0, 6).Parent = label
		end
		label.Parent = look.content
	end
	pressable(base, look, o)
	if o.key then
		local hint = make("Frame", {
			Name = "KeyHint", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, 5, 0, -5), Size = UDim2.fromOffset(20, 20), BackgroundColor3 = "light", ZIndex = 6, Parent = base,
		}, { Core.corner(4), Core.stroke("ink", 1.5), text(o.key, { size = "small", strong = true, color = "ink", align = "center", width = 20, height = 20, raw = true }) })
		Core.onDevice(function(device)
			hint.Visible = device.input == "mouse" and not base:FindFirstChild("Badge")
		end)
		UserInputService.InputBegan:Connect(function(input, taken)
			if not taken and input.KeyCode.Name == o.key and base:IsDescendantOf(game) and base.Visible and o.press then
				Core.sound("press")
				o.press()
			end
		end)
	end
	return base
end

-- true: a dot, a number: how many, false: gone. One dot at a time is enough on a screen.
function Basic.badge(on: GuiObject, what: any)
	local old = on:FindFirstChild("Badge")
	if old then
		old:Destroy()
	end
	if not what or what == 0 then
		return
	end
	local number = if type(what) == "number" then (if what > 99 then "99+" else tostring(what)) else "!"
	local dot = make("Frame", {
		Name = "Badge", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(1, -5, 0, 5), Size = UDim2.fromOffset(math.max(21, 9 + #number * 9), 21),
		BackgroundColor3 = "new", ZIndex = 8, Parent = on,
	}, { Core.corner(0.5), Core.stroke("ink", 2), text(number, { voice = "number", size = "small", color = "ink", align = "center", height = 21, raw = true }) })
	Core.pop(dot, 0.4)
end

-- A line of help beside a thing: under the pointer, with the controller on it, or after a long touch.
function Basic.tip(on: GuiObject, words: string)
	local tip: Frame? = nil
	local function show(is: boolean)
		if tip then
			tip:Destroy()
			tip = nil
		end
		if is then
			local layer = Core.layer("Notes")
			local scale = Core.device.scale
			local at = (on.AbsolutePosition - layer.AbsolutePosition) / scale
			local label = text(words, { size = "small", color = "light", align = "center" })
			local plate = make("Frame", {
				Name = "Tooltip", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.fromOffset(math.clamp(at.X + on.AbsoluteSize.X / scale / 2, 80, Core.device.units.X - 80), math.max(30, at.Y - 6)),
				AutomaticSize = Enum.AutomaticSize.XY, BackgroundColor3 = "dark", ZIndex = 9, Parent = layer,
			}, { Core.pad(5, 10), Core.corner(Core.style.shape.small), Core.stroke("light", 1, "Outer", 0.6), label })
			tip = plate
		end
	end
	on.MouseEnter:Connect(function()
		show(Core.device.input == "mouse")
	end)
	on.MouseLeave:Connect(function()
		show(false)
	end)
	on.SelectionGained:Connect(function()
		show(true)
	end)
	on.SelectionLost:Connect(function()
		show(false)
	end)
	on.TouchLongPress:Connect(function(_, state)
		show(state ~= Enum.UserInputState.End)
	end)
	on.Destroying:Connect(function()
		show(false)
	end)
end

--------------------------------------------------------------------------------------------------- cards, bars, numbers

export type Card = {
	width: number?,
	height: number?,
	color: Color3?, -- the colour of its rarity: Core.rarity("epic")
	bay: number?, -- how high the coloured part behind the picture is; the picture of the thing should fill it
	press: (() -> ())?,
	name: string?,
	order: number?,
	children: { any }?,
}

function Basic.card(o: Card): GuiObject
	local card = make(if o.press then "TextButton" else "Frame", {
		Name = o.name or "Card", LayoutOrder = o.order or 0, ClipsDescendants = false,
		Size = UDim2.new(if o.width then 0 else 1, o.width or 0, if o.height then 0 else 1, o.height or 0),
	})
	Skins.now().card(card, o.color, o.bay)
	if o.children then
		for _, child in o.children do
			child.Parent = card
		end
	end
	if o.press then
		pressable(card, { down = function(is: boolean)
			move(Core.scaleOf(card), { Scale = if is then 0.95 else 1 }, "quick")
		end, over = function() end }, o)
	end
	return card
end

export type Bar = {
	value: number?, -- 0 to 1
	text: string?, -- in the middle: "3 of 5"
	icon: string?,
	color: any?, -- "main"; "bad" for health. Never "good": green is what can be done now
	width: number?,
	height: number?, -- 18
	name: string?,
}

function Basic.bar(o: Bar): Frame
	local height = o.height or 18
	local track = make("Frame", { Name = o.name or "Bar", Size = UDim2.new(if o.width then 0 else 1, o.width or 0, 0, height) })
	local look = Skins.now().track(track, Core.color(o.color or "main"))
	local tell = look.show :: ((number) -> ())? -- some skins draw their bar themselves
	local label: TextLabel? = nil
	local function set(now: any)
		if type(now) == "number" then
			now = { value = now }
		end
		if now.value then
			local share = math.clamp(now.value, 0, 1)
			-- a round bar must stay as long as it is high, else its ends look bitten off
			move(look.fill, { Size = UDim2.new(share, 0, 1, 0) }, "soft")
			look.fill.Visible = share > 0.001
			if tell then
				tell(share)
			end
		end
		if now.text then
			local shown = label
			if not shown then
				-- in a low bar the plain font is easier to read than the font for numbers, and the line around it must stay thin
				local low = height < 24
				local new = text("", {
					name = "Label", voice = if low then "text" else "number", strong = true, size = if height < 22 then "small" elseif height < 30 then "text" else "lead", color = look.text, outline = look.outline, align = "center",
					height = height, raw = true, props = { ZIndex = 4 },
				})
				local line = new:FindFirstChildOfClass("UIStroke")
				if line and low then
					line.Thickness = 1.25
				end
				new.Parent = track
				label, shown = new, new
			end
			Core.set(shown :: TextLabel, now.text)
		end
	end
	look.fill.Size = UDim2.fromScale(math.clamp(o.value or 0, 0, 1), 1)
	set({ value = o.value or 0, text = o.text })
	if o.icon then
		-- without an outline an icon needs a small plate of its own, or it drowns in the colour of the bar
		local bare, size = Core.style.icons.line == nil, math.floor(height * 1.7)
		local small = Core.style.shape.small <= 3
		local seat = Core.box(size, size, { Name = "Icon", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0, 0.5), ZIndex = 5, Parent = track })
		if bare then
			seat.BackgroundTransparency, seat.BackgroundColor3 = 0, Core.color("card")
			Core.corner(if small then 2 else 0.5).Parent = seat
			Core.stroke("line", 1.5, "Inner").Parent = seat
		end
		local icon = Basic.icon(o.icon, if bare then math.floor(size * 0.66) else size, if bare then Core.legible(o.color or "main", seat.BackgroundColor3, 3.4) else nil)
		icon.AnchorPoint = Vector2.new(0.5, 0.5)
		icon.Position = UDim2.fromScale(0.5, 0.5)
		icon.Parent = seat
	end
	return Core.settable(track, set)
end

-- Runs a number from one value to another in about half a second.
local running: { [Instance]: RBXScriptConnection } = setmetatable({}, { __mode = "k" }) :: any
local function run(object: Instance, from: number, to: number, seconds: number, show: (number) -> ())
	if running[object] then
		running[object]:Disconnect()
	end
	if Core.device.calm or from == to then
		show(to)
		return
	end
	local start = os.clock()
	running[object] = RunService.Heartbeat:Connect(function()
		local t = math.min(1, (os.clock() - start) / seconds)
		show(from + (to - from) * (1 - (1 - t) ^ 3))
		if t >= 1 then
			show(to)
			running[object]:Disconnect()
		end
	end)
end

export type Counter = {
	icon: string?,
	value: number?,
	key: string?, -- a value of MyData to follow, "coins"
	name: string?,
	add: (() -> ())?, -- a small plus at the end, for a door to the shop
	size: number?, -- height, 38
	order: number?,
	word: string?, -- "coins": stands beside the number until it has changed twice
	plain: any?, -- a colour: only picture and number in this colour, no plate, for the head of a window; on: the colour it stands on
	on: any?,
}

-- Money and other numbers over the world. Counts to the new value and jumps when it grows.
function Basic.counter(o: Counter): GuiObject
	local height = o.size or 38
	local name, whole = o.name or o.key or "Counter", math.max(height, Core.least())
	local frame = make("Frame", { Name = if o.add then "Visual" else name, Size = UDim2.fromOffset(100, height), LayoutOrder = o.order or 0 })
	local base: GuiButton? = nil
	if o.add then -- the whole plate is the button, and on a phone it reaches a little further than what is seen
		local button = make("TextButton", { Name = name, BackgroundTransparency = 1, Size = UDim2.fromOffset(100, whole), LayoutOrder = o.order or 0 })
		frame.AnchorPoint, frame.Position, frame.Parent = Vector2.new(0, 0.5), UDim2.fromScale(0, 0.5), button
		base = button
	end
	if o.plain then
		frame.BackgroundTransparency = 1
	end
	local look = if o.plain then { text = Core.color(o.plain) } else Skins.now().plate(frame) :: any
	local own = o.icon ~= nil and Icons.own[o.icon] ~= nil
	local icon = if not o.icon then nil elseif own then Basic.icon(o.icon, math.floor(height * 0.74)) else Basic.icon(o.icon, math.floor(height * 0.74), if o.plain then look.text else look.a, if o.plain then look.text:Lerp(Core.color(o.on or "paper"), 0.45) else look.b)
	local number = text(if o.key then "..." else "0", { name = "Amount", voice = "number", size = "lead", color = look.text, outline = look.outline, raw = true })
	local word = if o.word then text(o.word, { name = "Word", size = "small", strong = true, color = look.text, outline = look.outline }) else nil
	local changes = 0
	local plus = nil
	if o.add then
		plus = make("Frame", { Name = "Plus", Size = UDim2.fromOffset(height - 14, height - 14), BackgroundColor3 = look.text }, { Core.corner(if Core.style.shape.small <= 3 then 2 else 0.5) })
		local sign = Icons.draw("plus", math.floor((height - 14) * 0.62), look.ground or Core.on(look.text), look.ground or Core.on(look.text))
		sign.AnchorPoint, sign.Position, sign.Parent = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5), plus
		pressable(base :: GuiButton, { down = function() end, over = function() end }, { press = o.add })
	end
	local row = make("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(0, height), AutomaticSize = Enum.AutomaticSize.X, Parent = frame }, {
		Core.list("across", 7), Core.pad(0, if o.plain then 0 elseif o.add then 8 else 13, 0, if o.plain then 0 elseif icon then 8 else 13),
		icon, number, word, plus,
	})
	Core.hug(frame, row, function(width)
		if base then
			base.Size = UDim2.fromOffset(width, whole)
		end
	end)
	local shown = o.value or 0
	if not o.key or o.value then
		number.Text = Core.short(shown) -- until the save is here it shows dots: a 0 would say that everything is gone
	end
	local function set(now: number)
		local before = shown
		shown = now
		changes += 1
		if word and changes >= 2 then -- he has seen what it counts
			word:Destroy()
			word = nil
		end
		run(frame, before, now, 0.55, function(value)
			number.Text = Core.short(if value == now then now else math.floor(value))
		end)
		if now > before then
			Core.pop(number, 0.22)
			if icon then
				Core.pop(icon, 0.3)
			end
		end
	end
	if o.key then
		Core.follow(o.key, function(new: any, old: any)
			if old == nil then
				shown = new or 0
				number.Text = Core.short(shown)
			else
				set(new or 0)
			end
		end, frame)
	end
	return Core.settable(base or frame, set)
end

export type Timer = {
	ends: number?, -- server time (Workspace:GetServerTimeNow() + seconds)
	seconds: number?, -- or a length from now
	done: (() -> ())?,
	size: any?,
	icon: boolean?,
	warn: number?, -- from here on it turns red and ticks, 10
	plain: boolean?, -- only the words, no plate
	color: any?,
	name: string?,
	order: number?,
}

function Basic.timer(o: Timer): GuiObject
	local ends = o.ends or (Workspace:GetServerTimeNow() + (o.seconds or 60))
	local warn = o.warn or 10
	local frame = make("Frame", { Name = o.name or "Timer", Size = UDim2.fromOffset(60, 34), BackgroundTransparency = 1, LayoutOrder = o.order or 0 })
	local look: any = if o.plain then { text = Core.color(o.color or "text") } else Skins.now().plate(frame)
	local label = text(Core.clock(ends - Workspace:GetServerTimeNow()), { name = "Time", voice = "number", size = o.size or "lead", color = look.text, outline = look.outline, raw = true })
	Core.hug(frame, make("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(0, 34), AutomaticSize = Enum.AutomaticSize.X, Parent = frame }, {
		Core.list("across", 6), if o.plain then nil else Core.pad(0, 14, 0, 8),
		if o.icon == false then nil else Icons.draw("clock", 20, look.text, look.ground or Core.color("paper")), label,
	}))
	local lastShown, over = -1, false
	task.spawn(function()
		while frame.Parent == nil do -- first it is made, then it is placed
			task.wait()
		end
		while frame:IsDescendantOf(game) do
			local left = math.max(0, ends - Workspace:GetServerTimeNow())
			local whole = math.ceil(left)
			if whole ~= lastShown then
				lastShown = whole
				label.Text = Core.clock(left)
				local late = whole <= warn and whole > 0
				label.TextColor3 = if late and not look.outline then Core.legible("bad", look.ground or "paper") elseif late then Core.color("gold") else look.text
				if late then
					Core.sound("tick")
					Core.pop(label, 0.15)
				end
			end
			if left <= 0 and not over then
				over = true
				local done = o.done
				if done then
					task.spawn(done)
				end
			end
			task.wait(0.1)
		end
	end)
	return Core.settable(frame, function(now: any)
		ends, over = now, false
	end)
end

export type Ring = { size: number?, width: number?, value: number?, color: any?, text: string?, name: string? }

-- A circle that fills clockwise from the top: waiting time of a skill, progress of a visit.
function Basic.ring(o: Ring): Frame
	local size, width = o.size or 48, o.width or 6
	local function circle(color: any, transparency: number): (Frame, UIStroke)
		local stroke = make("UIStroke", { Color = color, Thickness = width, BorderStrokePosition = Enum.BorderStrokePosition.Inner, Transparency = transparency })
		return make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1 }, { Core.corner(0.5), stroke }), stroke
	end
	local back = circle("dark", 0.45)
	local front, stroke = circle(o.color or "main", 0)
	local cone = make("UIGradient", { Type = Enum.GradientType.Conical, Rotation = -90, Parent = stroke })
	local label = if o.text then text(o.text, { voice = "number", size = math.floor(size * 0.34), align = "center", height = size, color = "light", outline = "ink", raw = true }) else nil
	local frame = make("Frame", { Name = o.name or "ProgressRing", Size = UDim2.fromOffset(size, size), BackgroundTransparency = 1 }, { back, front, label })
	local function set(now: any)
		local share = math.clamp(if type(now) == "table" then now.value or 0 else now, 0, 1)
		front.Visible = share > 0.002
		cone.Transparency = if share >= 0.998 then NumberSequence.new(0)
			else NumberSequence.new({
				NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(math.max(0.001, share - 0.002), 0),
				NumberSequenceKeypoint.new(math.min(0.999, share + 0.002), 1), NumberSequenceKeypoint.new(1, 1),
			})
		if label and type(now) == "table" and now.text then
			label.Text = now.text
		end
	end
	set(o.value or 0)
	return Core.settable(frame, set)
end

-- "+25" that jumps out of a place on the screen and is gone after a moment. where: a GuiObject or a Vector2 in pixels.
function Basic.jump(words: string, where: any, color: any?)
	local layer = Core.layer("Notes")
	local scale = Core.device.scale
	local at = if typeof(where) == "Vector2" then where else where.AbsolutePosition + where.AbsoluteSize / 2
	local spot = (at - layer.AbsolutePosition) / scale
	local label = text(words, { name = "FloatingText", voice = "number", size = "head", color = Core.legible(color or "gold", "ink", 4), outline = "ink", align = "center", raw = true })
	label.AnchorPoint = Vector2.new(0.5, 0.5)
	label.Position = UDim2.fromOffset(spot.X, spot.Y)
	label.Parent = layer
	Core.pop(label, 0.5)
	move(label, { Position = UDim2.fromOffset(spot.X + math.random(-14, 14), spot.Y - 46) }, "soft")
	task.delay(0.7, function()
		move(label, { TextTransparency = 1 }, "soft")
		local line = label:FindFirstChildOfClass("UIStroke")
		if line then
			move(line, { Transparency = 1 }, "soft")
		end
		task.wait(0.5)
		label:Destroy()
	end)
end

--------------------------------------------------------------------------------------------------- things to set

export type Switch = { on: boolean?, change: ((boolean) -> ())?, name: string? }

local function knob(parent: GuiObject): Frame
	local one = make("Frame", { Name = "Knob", AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(25, 25), BackgroundColor3 = "light", ZIndex = 4, Parent = parent })
	Skins.now().knob(one)
	return one
end

-- Left is off, right is on: the groove is filled, the knob stands at the other end and a tick or a line lies in the free half.
function Basic.switch(o: Switch): TextButton
	local on = o.on == true
	local base = make("TextButton", { Name = o.name or "Switch", BackgroundTransparency = 1, Size = UDim2.fromOffset(76, Core.least()) })
	local track = make("Frame", { Name = "Track", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, -12, 0, 20), Parent = base })
	local look = Skins.now().track(track, Core.color("main"), true)
	local grip = knob(track)
	local full, tell = look.fill, look.show :: ((number) -> ())?
	local front = Core.on("main")
	local signs = { [true] = Icons.draw("check", 14, front, front), [false] = Icons.draw("minus", 14, Core.color("soft"), Core.color("soft")) }
	for is, sign in signs do
		sign.AnchorPoint, sign.Position, sign.ZIndex, sign.Parent = Vector2.new(0.5, 0.5), UDim2.fromScale(if is then 0.3 else 0.7, 0.5), 3, track
	end
	local function show(at_once: boolean?)
		signs[true].Visible, signs[false].Visible = on, not on
		full.Size, full.Visible = UDim2.fromScale(1, 1), on
		if tell then
			tell(if on then 1 else 0)
		end
		local goal = { Position = UDim2.new(if on then 1 else 0, if on then -9 else 9, 0.5, 0) }
		if at_once then
			grip.Position = goal.Position
		else
			move(grip, goal, "quick")
		end
	end
	show(true)
	base.Activated:Connect(function()
		on = not on
		Core.sound("toggle")
		show()
		if o.change then
			o.change(on)
		end
	end)
	return Core.settable(base, function(now: any)
		on = now == true
		show()
	end)
end

export type Slider = { value: number?, steps: number?, change: ((number) -> ())?, width: number?, name: string?, usual: number? } -- usual: a small ring shows where it stands for everybody

-- 0 to 1. Drag it, tap on the line, or left and right on a controller or keyboard while it is chosen.
function Basic.slider(o: Slider): TextButton
	local width, steps, value = o.width or 200, o.steps or 10, math.clamp(o.value or 0.5, 0, 1)
	local base = make("TextButton", { Name = o.name or "Slider", BackgroundTransparency = 1, Size = UDim2.fromOffset(width, Core.least()) })
	local track = make("Frame", { Name = "Track", AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 14, 0.5, 0), Size = UDim2.new(1, -28, 0, 10), Parent = base })
	local look = Skins.now().track(track, Core.color("main"))
	local grip = knob(track)
	local was: Frame? = nil
	if o.usual then
		was = make("Frame", { Name = "Usual", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(o.usual, 0.5), Size = UDim2.fromOffset(14, 14), BackgroundTransparency = 1, ZIndex = 3, Parent = track }, { Core.corner(0.5), Core.stroke("soft", 2, "Inner") })
	end
	local function show()
		if was then
			was.Visible = math.abs(value - (o.usual or 0)) > 0.03
		end
		grip.Position = UDim2.fromScale(value, 0.5)
		look.fill.Size = UDim2.fromScale(value, 1)
		look.fill.Visible = value > 0.001
		local tell = look.show :: ((number) -> ())?
		if tell then
			tell(value)
		end
	end
	local function choose(now: number)
		now = math.clamp(math.floor(now * steps + 0.5) / steps, 0, 1)
		if now ~= value then
			value = now
			show()
			Core.sound("tick")
			if o.change then
				o.change(value)
			end
		end
	end
	show()
	local held: InputObject? = nil
	local function to(input: InputObject)
		choose((input.Position.X - track.AbsolutePosition.X) / track.AbsoluteSize.X)
	end
	base.InputBegan:Connect(function(input: InputObject)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			held = input
			to(input)
		elseif input.KeyCode == Enum.KeyCode.DPadLeft or input.KeyCode == Enum.KeyCode.Left then
			choose(value - 1 / steps)
		elseif input.KeyCode == Enum.KeyCode.DPadRight or input.KeyCode == Enum.KeyCode.Right then
			choose(value + 1 / steps)
		end
	end)
	UserInputService.InputChanged:Connect(function(input)
		if held and (input == held or input.UserInputType == Enum.UserInputType.MouseMovement) then
			to(input)
		end
	end)
	UserInputService.InputEnded:Connect(function(input)
		if held and (input == held or input.UserInputType == Enum.UserInputType.MouseButton1) then
			held = nil
		end
	end)
	return Core.settable(base, function(now: any)
		value = math.clamp(now, 0, 1)
		show()
	end)
end

export type Search = { hint: string?, change: ((string) -> ())?, width: number?, name: string?, limit: number?, icon: string? }

-- A field to type into. What is typed stays on this device: it filters a list or is sent as a code, others never see it.
function Basic.search(o: Search): Frame
	local frame = make("Frame", { Name = o.name or "Search", Size = UDim2.new(if o.width then 0 else 1, o.width or 0, 0, Core.least()) })
	Skins.now().field(frame)
	local box = make("TextBox", {
		Name = "Input", Position = UDim2.fromOffset(38, 0), Size = UDim2.new(1, -48, 1, 0), PlaceholderText = o.hint or "Search", PlaceholderColor3 = Core.legible("soft", frame.BackgroundColor3, 4.6),
		FontFace = Core.font("text", true), TextSize = Core.textSize("text"), TextColor3 = Core.legible("text", frame.BackgroundColor3, 7), TextXAlignment = Enum.TextXAlignment.Left, ClipsDescendants = true, Parent = frame,
	})
	local icon = Icons.draw(o.icon or "search", 20, Core.legible("soft", frame.BackgroundColor3, 4.5), frame.BackgroundColor3)
	icon.AnchorPoint = Vector2.new(0, 0.5)
	icon.Position = UDim2.new(0, 11, 0.5, 0)
	icon.Parent = frame
	box:GetPropertyChangedSignal("Text"):Connect(function()
		if #box.Text > (o.limit or 24) then
			box.Text = box.Text:sub(1, o.limit or 24)
		elseif o.change then
			o.change(box.Text)
		end
	end)
	return Core.settable(frame, function(now: any)
		box.Text = tostring(now)
	end)
end

export type Hold = { text: string, icon: string?, seconds: number?, done: () -> (), kind: string?, width: number?, height: number? }

-- For things that cannot be taken back: the finger must stay on it until the bar is full.
function Basic.hold(o: Hold): TextButton
	local seconds = o.seconds or 0.8
	local base = Basic.button({ text = o.text, icon = o.icon, kind = o.kind or "bad", width = o.width or 190, height = o.height, sound = "" })
	local bar = make("Frame", { Name = "HoldFill", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 8, 1, -9), Size = UDim2.new(0, 0, 0, 4), BackgroundColor3 = "light", ZIndex = 6, Parent = base }, { Core.corner(0.5) })
	local since: number? = nil
	base:GetPropertyChangedSignal("GuiState"):Connect(function()
		local down = base.GuiState == Enum.GuiState.Press
		if down and not since then
			local mine = os.clock()
			since = mine
			task.spawn(function()
				while since == mine do
					local t = (os.clock() - mine) / seconds
					bar.Size = UDim2.new(math.min(1, t), -16 * math.min(1, t), 0, 4)
					if t >= 1 then
						since = nil
						Core.sound("press")
						o.done()
					end
					task.wait()
				end
				bar.Size = UDim2.fromOffset(0, 4)
			end)
		elseif not down then
			since = nil
		end
	end)
	return base
end

export type Tab = { name: string, text: string?, icon: string? }
export type Tabs = { list: { Tab }, chosen: string?, change: (string) -> (), how: string?, width: number?, name: string? }

-- "across" above a list, "down" at the left side of a window.
function Basic.tabs(o: Tabs): Frame
	local down = o.how == "down"
	local width = o.width or (if down then 118 else 116)
	local frame = make("Frame", {
		Name = o.name or "Tabs", BackgroundTransparency = 1,
		Size = if down then UDim2.new(0, width, 1, 0) else UDim2.new(1, 0, 0, Core.least()),
	}, { Core.list(if down then "down" else "across", Core.GAP, "start") })
	local chosen = o.chosen or o.list[1].name
	local function draw()
		for _, child in frame:GetChildren() do
			if child:IsA("GuiObject") then
				child:Destroy()
			end
		end
		for i, tab in o.list do
			local is = tab.name == chosen
			local base = make("TextButton", { Name = tab.name, Size = UDim2.fromOffset(width, Core.least()), LayoutOrder = i })
			local look = Skins.now().tab(base, is)
			local row = Core.box(nil, nil, { Parent = base }, { Core.list("across", 6, "center", if down then "start" else "center"), Core.pad(0, 8) })
			if tab.icon then
				Icons.draw(tab.icon, 22, look.text, look.text:Lerp(base.BackgroundColor3, 0.5)).Parent = row
			end
			if tab.text then
				local label = text(tab.text, { voice = "button", size = "text", color = look.text, outline = look.outline })
				label.AutomaticSize, label.Size = Enum.AutomaticSize.X, UDim2.fromOffset(0, 30)
				Core.squeeze(label, width - (if tab.icon then 48 else 20), Core.textSize("small", "button"))
				label.Parent = row
			end
			base.Parent = frame
			base.Activated:Connect(function()
				if tab.name ~= chosen then
					chosen = tab.name
					Core.sound("press")
					draw()
					o.change(chosen)
				end
			end)
		end
	end
	draw()
	return Core.settable(frame, function(now: any)
		chosen = now
		draw()
	end)
end

export type Hotbar = { slots: number?, items: { any }, pick: (number) -> (), chosen: number? }

-- Up to nine things at the lower edge. items[i] = { icon = "sword", count = 3, wait = 0 to 1 } or nil. Keys 1 to 9 work.
function Basic.hotbar(o: Hotbar): Frame
	local count, chosen = math.min(9, o.slots or 5), o.chosen or 0
	local _, room = Core.dock()
	local size = if Core.device.input == "touch" then math.clamp(math.floor((room + 6) / count) - 6, Core.least(), math.max(50, Core.finger())) else 50
	local frame = make("Frame", { Name = "Hotbar", BackgroundTransparency = 1, Size = UDim2.fromOffset(count * (size + 6) - 6, size + 4) }, { Core.list("across", 6, "center", "center") })
	local function pick(i: number)
		if o.items[i] then
			chosen = if chosen == i then 0 else i
			Core.sound("press")
			o.pick(chosen)
			Core.set(frame, o.items)
		end
	end
	local function draw()
		for _, child in frame:GetChildren() do
			if child:IsA("GuiObject") then
				child:Destroy()
			end
		end
		for i = 1, count do
			local item = o.items[i]
			local is = chosen == i
			local slot = make("TextButton", { Name = `Slot{i}`, Size = UDim2.fromOffset(size, size), LayoutOrder = i, Parent = frame })
			local look = Skins.now().plate(slot)
			local corner = slot:FindFirstChildOfClass("UICorner")
			if corner then
				corner.CornerRadius = UDim.new(0, Core.style.shape.small)
			end
			if is then
				local ring = Core.stroke(look.text, 4, "Inner")
				ring.Name, ring.Parent = "Chosen", slot
				Core.pop(slot, 0.12)
			end
			if item then
				local icon = Basic.icon(item.icon, math.floor(size * 0.6), item.a or look.a, item.b or look.b)
				icon.AnchorPoint = Vector2.new(0.5, 0.5)
				icon.Position = UDim2.fromScale(0.5, 0.5)
				icon.Parent = slot
				if item.count then
					local number = text(tostring(item.count), { voice = "number", size = "small", color = look.text, outline = look.outline, align = "right", raw = true })
					number.AnchorPoint = Vector2.new(1, 1)
					number.Position = UDim2.new(1, -4, 1, -1)
					number.Parent = slot
				end
				if item.wait and item.wait > 0 then
					local ring = Basic.ring({ size = size - 6, width = 5, value = 1 - item.wait, color = look.text })
					ring.Position = UDim2.fromOffset(3, 3)
					ring.Parent = slot
				end
			end
			if Core.device.input == "mouse" then
				local key = text(tostring(i), { voice = "number", size = "tiny", color = look.text, outline = look.outline, raw = true })
				key.Position = UDim2.fromOffset(5, 2)
				key.Parent = slot
			end
			slot.Activated:Connect(function()
				pick(i)
			end)
		end
	end
	draw()
	local KEYS = { "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine" }
	UserInputService.InputBegan:Connect(function(input, taken)
		local i = table.find(KEYS, input.KeyCode.Name)
		if i and not taken and i <= count and frame:IsDescendantOf(game) then
			pick(i)
		end
	end)
	return Core.settable(frame, function(items: any)
		o.items = items
		draw()
	end)
end

return Basic

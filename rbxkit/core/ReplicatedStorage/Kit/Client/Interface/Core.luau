--!strict
-- @part interface-core | colours, fonts, one scale for every screen, springs, and the one function that makes screen objects | needs spr
--
-- Games use it through UI, never directly. It holds what every part needs:
--   Core.make("Frame", { Name = "Row", Size = UDim2.fromOffset(200, 44), BackgroundColor3 = "paper" }, { child, child })
-- A colour may be a name of the style ("main", "ink"), a name with a step ("main-12" darker, "main+12" lighter) or "#RRGGBB".
-- A function as value listens: Activated = function() … end.
--
-- Units: the design is drawn for a phone lying on its side (about 400 units high). One UIScale per layer makes it larger on
-- tablets, monitors and televisions, so 44 units are never less than 41 pixels and grow with the screen. Windows and questions grow
-- a little more than the HUD (device.glass): on a monitor a window may use the room, the HUD must not.
-- It does not know any single window or screen of a game.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local spr = require("@game/ReplicatedStorage/Kit/Libraries/spr")

export type FontPlan = { family: string, weight: string?, strong: string?, grow: number?, upper: boolean? }
export type Style = {
	id: string,
	title: string,
	fonts: { title: FontPlan, text: FontPlan, number: FontPlan },
	colors: { [string]: string },
	rarity: { string },
	shape: { skin: string, corner: number, small: number, stroke: number, edge: number, pad: number },
	pattern: { kind: string, strength: number, size: number },
	motion: { damping: number, speed: number, enter: string, press: number },
	icons: { a: string, b: string, line: string? },
	sounds: { [string]: string },
	[string]: any,
}
export type Device = {
	view: Vector2, -- pixels of the whole screen
	units: Vector2, -- the safe area below the top bar, in design units
	scale: number, -- pixels per unit
	glass: number, -- how much larger than the HUD windows are drawn, 1 on a phone
	room: Vector2, -- units for windows: units / glass
	small: boolean, -- a phone, or a window as low as one
	input: "touch" | "gamepad" | "mouse",
	calm: boolean, -- the player asked for less motion
}
export type Props = { [string]: any }

local Core = {}

Core.HEAD = 53 -- the head of a window in every style: the title at the left, the own money and the cross at the right
Core.IN = 13 -- the margin inside a window
Core.GAP = 8 -- between equal things

Core.style = nil :: any
Core.device = { view = Vector2.new(844, 390), units = Vector2.new(888, 349), scale = 0.95, glass = 1, room = Vector2.new(888, 349), small = true, input = "mouse", calm = false } :: Device

-- Four sizes of letters and no fifth: a title, a name or a button, a sentence, a note. Two more for the one number of a result and for the
-- name of the game. They are the size of the letters (the em); TextSize of Roblox is the height of the line, and `grow` of the
-- style leads from one to the other. small is 11.8 points on a phone: nothing on the screen is smaller.
Core.sizes = { small = 12.5, text = 15.5, lead = 19, title = 25, big = 38, huge = 60, tiny = 12.5, head = 19 } :: { [string]: number }

--------------------------------------------------------------------------------------------------- colour

local COLOR_KEYS = {
	BackgroundColor3 = true, TextColor3 = true, BorderColor3 = true, ImageColor3 = true, Color = true, ScrollBarImageColor3 = true,
	PlaceholderColor3 = true, GroupColor3 = true, TextStrokeColor3 = true, FillColor = true, OutlineColor = true,
}
local WHITE, BLACK = Color3.new(1, 1, 1), Color3.new(0, 0, 0)

-- Colours with a fixed meaning that an older style may not know yet. good: can be done now. off, edge: not now. bad: something is lost.
-- gold: the money of the game. robux: real money. new: only behind the word "New".
local ELSE = { edge = "line", new = "gold", robux = "#754481", wood = "dark", portrait = "line" } :: { [string]: string }

local function channel(value: number): number
	return if value <= 0.03928 then value / 12.92 else ((value + 0.055) / 1.055) ^ 2.4
end

-- Brightness as the eye sees it, 0 to 1 (WCAG).
function Core.light(color: Color3): number
	return 0.2126 * channel(color.R) + 0.7152 * channel(color.G) + 0.0722 * channel(color.B)
end

-- 1 is no difference, 4.5 is the least for text.
function Core.contrast(a: Color3, b: Color3): number
	local one, two = Core.light(a), Core.light(b)
	return (math.max(one, two) + 0.05) / (math.min(one, two) + 0.05)
end

-- "main", "main-12", "#FFC21A" or a Color3. The step is in percent: minus goes to black, plus to white.
function Core.color(value: any): Color3
	if typeof(value) == "Color3" then
		return value
	end
	local text = tostring(value)
	if text:sub(1, 1) == "#" then
		return Color3.fromHex(text)
	end
	local name, step = text:match("^([%w_]+)([%+%-]%d+)$")
	local hex = Core.style and Core.style.colors[name or text]
	if not hex and Core.style then
		local other = ELSE[name or text]
		hex = if other and other:sub(1, 1) == "#" then other elseif other then Core.style.colors[other] else nil
	end
	if not hex then
		error(`The style has no colour "{name or text}". It knows: {Core.colorNames()}`, 3)
	end
	local color = Color3.fromHex(hex)
	if step then
		local amount = tonumber(step) :: number / 100
		color = if amount < 0 then color:Lerp(BLACK, -amount) else color:Lerp(WHITE, amount)
	end
	return color
end

function Core.colorNames(): string
	local names = {}
	for name in Core.style.colors do
		table.insert(names, name)
	end
	table.sort(names)
	return table.concat(names, ", ")
end

-- The better of light and ink on a coloured ground.
function Core.on(ground: any): Color3
	local color = Core.color(ground)
	local light, ink = Core.color("light"), Core.color("ink")
	return if Core.contrast(color, light) >= math.min(4.5, Core.contrast(color, ink)) then light else ink
end

-- The same colour, as much darker or lighter as it takes to be read on a ground: "Ready" in green, a name in the colour of the game.
function Core.legible(value: any, ground: any, least: number?): Color3
	local color, below = Core.color(value), Core.color(ground)
	local to = if Core.light(below) > 0.18 then Core.color("ink") else Core.color("light")
	for step = 0, 10 do
		local now = color:Lerp(to, step / 10)
		if Core.contrast(now, below) >= (least or 5) then
			return now
		end
	end
	return to
end

-- The other way round: the ground gives way until light words can be read on it.
function Core.deepen(ground: any, words: any?): Color3
	local color, light = Core.color(ground), Core.color(words or "light")
	for step = 0, 10 do
		local now = color:Lerp(BLACK, step / 14)
		if Core.contrast(now, light) >= 4.7 then
			return now
		end
	end
	return color
end

-- common 1, uncommon 2, rare 3, epic 4, legend 5
local RARITY = { common = 1, uncommon = 2, rare = 3, epic = 4, legend = 5 }
function Core.rarity(value: any): Color3
	local place = if type(value) == "number" then value else RARITY[value or "common"] or 1
	return Color3.fromHex(Core.style.rarity[math.clamp(place, 1, 5)])
end

--------------------------------------------------------------------------------------------------- text

local fonts: { [string]: Font } = {}

-- voice: "title", "text" or "number"; strong takes the heavier cut of it.
function Core.font(voice: string, strong: boolean?): Font
	local key = voice .. (if strong then "!" else "")
	if not fonts[key] then
		local plan: FontPlan = Core.style.fonts[voice]
		local weight = (strong and plan.strong) or plan.weight or "Regular"
		fonts[key] = Font.new(`rbxasset://fonts/families/{plan.family}.json`, (Enum.FontWeight :: any)[weight])
	end
	return fonts[key]
end

-- grow: height of a line of this font for letters of size 1, times what makes a small or wide font look as large as the others.
function Core.textSize(size: any, voice: string?): number
	local units = if type(size) == "number" then size else Core.sizes[size or "text"]
	if not units then
		error(`Text sizes are small, text, lead, title, big, huge or a number, not "{tostring(size)}"`, 3)
	end
	return math.floor(units * (Core.style.fonts[voice or "text"].grow or 1.26) + 0.5)
end

-- 950 -> "950", 1250 -> "1,250", 12500 -> "12.5K", 3400000 -> "3.4M"
local STEPS = { { 1e15, "Qa" }, { 1e12, "T" }, { 1e9, "B" }, { 1e6, "M" }, { 1e3, "K" } }
function Core.short(value: number): string
	local sign = if value < 0 then "-" else ""
	local amount = math.abs(value)
	if amount < 10000 then
		local whole = tostring(math.floor(amount))
		return sign .. (if #whole > 3 then whole:sub(1, #whole - 3) .. "," .. whole:sub(-3) else whole)
	end
	for _, step in STEPS do
		local size, letter = step[1] :: number, step[2] :: string
		if amount >= size then
			local part = amount / size
			local digits = if part >= 100 then 0 elseif part >= 10 then 1 else 2
			local cut = math.floor(part * 10 ^ digits) / 10 ^ digits -- never round up: 999,999 is not 1M yet
			local text = string.format(`%.{digits}f`, cut)
			if digits > 0 then
				text = text:gsub("0+$", ""):gsub("%.$", "")
			end
			return sign .. text .. letter
		end
	end
	return sign .. tostring(math.floor(amount))
end

-- 65 -> "1:05", 3700 -> "1:01:40", 200000 -> "2d 7h"
function Core.clock(seconds: number): string
	local whole = math.max(0, math.ceil(seconds))
	local hours = whole // 3600
	if hours >= 48 then
		return `{hours // 24}d {hours % 24}h`
	elseif hours > 0 then
		return string.format("%d:%02d:%02d", hours, whole // 60 % 60, whole % 60)
	end
	return string.format("%d:%02d", whole // 60, whole % 60)
end

--------------------------------------------------------------------------------------------------- objects

-- What Roblox gives a new object is what makes a screen look unfinished, so these are always replaced.
local PLAIN: { [string]: Props } = {
	Frame = { BorderSizePixel = 0 },
	CanvasGroup = { BorderSizePixel = 0 },
	TextLabel = { BorderSizePixel = 0, BackgroundTransparency = 1, Text = "" },
	TextButton = { BorderSizePixel = 0, AutoButtonColor = false, Text = "" },
	TextBox = { BorderSizePixel = 0, BackgroundTransparency = 1, Text = "", ClearTextOnFocus = false },
	ImageLabel = { BorderSizePixel = 0, BackgroundTransparency = 1 },
	ImageButton = { BorderSizePixel = 0, BackgroundTransparency = 1, AutoButtonColor = false },
	ScrollingFrame = { BorderSizePixel = 0, BackgroundTransparency = 1, CanvasSize = UDim2.new(), ScrollBarThickness = 6 },
	ViewportFrame = { BorderSizePixel = 0, BackgroundTransparency = 1 },
	UIListLayout = { SortOrder = Enum.SortOrder.LayoutOrder },
	UIGridLayout = { SortOrder = Enum.SortOrder.LayoutOrder },
}

local function put(object: any, key: string, value: any)
	if type(value) == "function" then
		object[key]:Connect(value)
	elseif COLOR_KEYS[key] and type(value) == "string" then
		object[key] = if key == "Color" and object.ClassName == "UIGradient" then ColorSequence.new(Core.color(value)) else Core.color(value)
	else
		object[key] = value
	end
end

local function add(object: Instance, child: any, order: { number })
	if type(child) == "table" then
		for _, inner in child do
			add(object, inner, order)
		end
	elseif child then
		if child:IsA("GuiObject") then
			order[1] += 1
			if child.LayoutOrder == 0 then
				child.LayoutOrder = order[1]
			end
		end
		child.Parent = object
	end
end

-- Makes one object with everything in it. The parent is set last, children keep the order in which they are written.
function Core.make(class: string, props: Props?, children: { any }?): any
	local object = Instance.new(class :: any) :: any
	for key, value in PLAIN[class] or {} do
		object[key] = value
	end
	local parent = nil
	for key, value in props or {} do
		if key == "Parent" then
			parent = value
		else
			put(object, key, value)
		end
	end
	if children then
		add(object, children, { 0 })
	end
	if parent then
		object.Parent = parent
	end
	return object
end
local make = Core.make

function Core.corner(radius: number): UICorner
	return make("UICorner", { CornerRadius = if radius <= 1 then UDim.new(radius, 0) else UDim.new(0, radius) })
end

-- where: "Outer" (default), "Center", "Inner"
function Core.stroke(color: any, thickness: number, where: string?, transparency: number?): UIStroke
	return make("UIStroke", {
		Color = color, Thickness = thickness, Transparency = transparency or 0, ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
		BorderStrokePosition = (Enum.BorderStrokePosition :: any)[where or "Outer"],
	})
end

-- Outline of letters. Text over the world always needs one.
function Core.outline(color: any, thickness: number, transparency: number?): UIStroke
	return make("UIStroke", { Color = color, Thickness = thickness, Transparency = transparency or 0, ApplyStrokeMode = Enum.ApplyStrokeMode.Contextual })
end

function Core.shadow(color: any, y: number, blur: number?, transparency: number?): UIShadow
	return make("UIShadow", { Color = color, Offset = UDim2.fromOffset(0, y), BlurRadius = UDim.new(0, blur or 0), Transparency = transparency or 0 })
end

-- From one colour to the other, from top to bottom; turn changes the direction in degrees.
function Core.fade(from: any, to: any, turn: number?): UIGradient
	return make("UIGradient", { Color = ColorSequence.new(Core.color(from), Core.color(to)), Rotation = turn or 90 })
end

local function steps(points: { { number } }): NumberSequence
	local keys = {}
	for _, point in points do
		table.insert(keys, NumberSequenceKeypoint.new(point[1], point[2]))
	end
	return NumberSequence.new(keys)
end

-- How far a linear gradient reaches: from edge to edge through the middle, along its own direction (measured, not in the
-- documentation: on a long flat box a turned gradient is short). Scale stretches it, so every cut is written as a share
-- of the way from corner to corner.
local function stretch(size: Vector2, angle: number): (number, number)
	local c, s = math.abs(math.cos(math.rad(angle))), math.abs(math.sin(math.rad(angle)))
	local own = math.min(if c > 1e-4 then size.X / c else math.huge, if s > 1e-4 then size.Y / s else math.huge)
	local corners = size.X * c + size.Y * s
	return corners / own, corners
end

local function watch(object: GuiObject, see: (Vector2) -> ())
	local function look()
		local size = object.AbsoluteSize
		if size.X > 0 and size.Y > 0 then
			see(size)
		end
	end
	object:GetPropertyChangedSignal("AbsoluteSize"):Connect(look)
	look()
end

-- A dashed line as long as its parent: long is one dash and the gap behind it.
function Core.dashes(frame: GuiObject, long: number, share: number?)
	local gradient = make("UIGradient", { TileMode = Enum.GradientTileMode.Repeat, Transparency = steps({ { 0, 0 }, { (share or 0.58) - 0.01, 0 }, { (share or 0.58) + 0.01, 1 }, { 1, 1 } }), Parent = frame })
	watch(frame, function(size)
		local down = size.Y > size.X
		gradient.Rotation, gradient.Scale = if down then 90 else 0, math.clamp(long * Core.device.scale / math.max(size.X, size.Y), 0.004, 1)
	end)
end

-- Diagonal stripes over the whole parent. wide is the length of one light and one dark stripe together.
function Core.stripes(parent: GuiObject, color: any, transparency: number, wide: number, turn: number?): Frame
	local angle = turn or 45
	local gradient = make("UIGradient", {
		Rotation = angle, TileMode = Enum.GradientTileMode.Repeat, Transparency = steps({ { 0, 0 }, { 0.49, 0 }, { 0.51, 1 }, { 1, 1 } }),
	})
	local frame = make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = color, BackgroundTransparency = transparency, Parent = parent }, { gradient })
	watch(frame, function(size)
		local more, corners = stretch(size, angle)
		gradient.Scale = wide * Core.device.scale / corners * more
	end)
	return frame
end

-- A stroke that looks sewn: long is one stitch and the gap behind it.
function Core.stitch(color: any, thickness: number, long: number): UIStroke
	local gradient = make("UIGradient", { Rotation = 45, TileMode = Enum.GradientTileMode.Repeat, Scale = 0.08, Transparency = steps({ { 0, 0 }, { 0.58, 0 }, { 0.6, 1 }, { 1, 1 } }) })
	local stroke = make("UIStroke", { Color = color, Thickness = thickness, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, BorderStrokePosition = Enum.BorderStrokePosition.Inner }, { gradient })
	stroke.AncestryChanged:Connect(function()
		local parent = stroke.Parent :: GuiObject?
		if parent then
			watch(parent, function(size)
				local more, corners = stretch(size, 45)
				gradient.Scale = math.clamp(long * 0.7071 * Core.device.scale / corners * more, 0.004, 1)
			end)
		end
	end)
	return stroke
end

-- Takes two opposite corners off a box. rising = true: top left and bottom right stay, the other two go.
function Core.cut(frame: GuiObject, leg: number, rising: boolean): UIGradient
	local angle = if rising then -45 else 45
	local gradient = make("UIGradient", { Rotation = angle, Parent = frame })
	watch(frame, function(size)
		local more, corners = stretch(size, angle)
		local t = math.clamp(leg * Core.device.scale * 0.7071 / corners, 0.001, 0.45)
		local soft = math.min(t * 0.5, 0.6 / corners)
		gradient.Scale = more
		gradient.Transparency = steps({ { 0, 1 }, { t - soft, 1 }, { t + soft, 0 }, { 1 - t - soft, 0 }, { 1 - t + soft, 1 }, { 1, 1 } })
	end)
	return gradient
end

-- Keeps the part of a box of w x h units that lies on this side of a line: through (x, y), measured from the middle,
-- with the normal (nx, ny) pointing to the side that goes away.
function Core.slice(frame: GuiObject, w: number, h: number, x: number, y: number, nx: number, ny: number): UIGradient
	local long = math.sqrt(nx * nx + ny * ny)
	local angle = math.deg(math.atan2(ny, nx))
	local more, corners = stretch(Vector2.new(w, h), angle)
	local t = math.clamp(0.5 + (x * nx + y * ny) / long / corners, 0.01, 0.99)
	local soft = 0.4 / corners
	return make("UIGradient", { Rotation = angle, Scale = more, Transparency = steps({ { 0, 0 }, { t - soft, 0 }, { t + soft, 1 }, { 1, 1 } }), Parent = frame })
end

-- pad(8) all sides, pad(8, 12) up and down 8, sides 12, pad(top, right, bottom, left)
function Core.pad(top: number, right: number?, bottom: number?, left: number?): UIPadding
	local side = right or top
	return make("UIPadding", {
		PaddingTop = UDim.new(0, top), PaddingRight = UDim.new(0, side),
		PaddingBottom = UDim.new(0, bottom or top), PaddingLeft = UDim.new(0, left or side),
	})
end

-- how: "across" or "down"; align: "start", "center", "end" (across the direction); spread: "start", "center", "end", "between"
function Core.list(how: string, gap: number?, align: string?, spread: string?): UIListLayout
	local across = how == "across"
	local side, main = align or "center", spread or "start"
	local horizontal = { start = "Left", center = "Center", ["end"] = "Right", between = "Left" }
	local vertical = { start = "Top", center = "Center", ["end"] = "Bottom", between = "Top" }
	local layout = make("UIListLayout", {
		FillDirection = if across then Enum.FillDirection.Horizontal else Enum.FillDirection.Vertical,
		Padding = UDim.new(0, gap or 0),
		HorizontalAlignment = (Enum.HorizontalAlignment :: any)[horizontal[if across then main else side]],
		VerticalAlignment = (Enum.VerticalAlignment :: any)[vertical[if across then side else main]],
	})
	if main == "between" then
		layout[if across then "HorizontalFlex" else "VerticalFlex"] = Enum.UIFlexAlignment.SpaceBetween
	end
	return layout
end

-- Keeps a line of words inside `room` units by making the letters smaller, never below `least`; what is still too long ends in dots.
-- The label has a fixed height.
-- room: a number, or a function that finds it. Core.tight(label) looks again when the room has changed.
local tighten: { [Instance]: () -> () } = setmetatable({}, { __mode = "k" }) :: any
function Core.tight(label: Instance)
	local see = tighten[label]
	if see then
		see()
	end
end
function Core.squeeze(label: TextLabel, space: number | (() -> number), least: number?)
	local wish, height, low = label.TextSize, label.Size.Y.Offset, least or 10
	local cut = false
	local function see()
		local unit = label.AbsoluteSize.Y / height
		if unit <= 0 or label.Text == "" then
			return
		end
		local room = if type(space) == "function" then space() else space
		if room < 12 then
			return -- not laid out yet
		end
		local have = label.TextBounds.X / unit
		local should = math.clamp(math.floor(wish * room / (have * wish / label.TextSize)), math.min(low, wish), wish)
		if have > room + 0.5 or should > label.TextSize + 1 then
			label.TextSize = should
		end
		if should <= low and have > room + 0.5 and label.AutomaticSize ~= Enum.AutomaticSize.None then
			label.AutomaticSize, label.TextTruncate, label.Size = Enum.AutomaticSize.None, Enum.TextTruncate.AtEnd, UDim2.fromOffset(room, height)
			cut = true
		end
	end
	label:GetPropertyChangedSignal("Text"):Connect(function()
		if cut then -- other words: begin anew
			cut = false
			label.AutomaticSize, label.TextTruncate, label.Size, label.TextSize = Enum.AutomaticSize.X, Enum.TextTruncate.None, UDim2.fromOffset(0, height), wish
		end
	end)
	label:GetPropertyChangedSignal("TextBounds"):Connect(see)
	label:GetPropertyChangedSignal("AbsoluteSize"):Connect(see)
	tighten[label] = see
	see()
end

-- Makes a frame exactly as wide as the row in it. AutomaticSize would count every piece of decoration as well.
-- The row needs a fixed height in units. wide(units) runs after each change.
function Core.hug(frame: GuiObject, row: GuiObject, wide: ((number) -> ())?)
	local height = row.Size.Y.Offset
	local function see()
		local unit = row.AbsoluteSize.Y / height
		if unit > 0 and row.AbsoluteSize.X > 0 then
			local width = math.ceil(row.AbsoluteSize.X / unit)
			if frame.Size.X.Offset ~= width then
				frame.Size = UDim2.new(0, width, frame.Size.Y.Scale, frame.Size.Y.Offset)
				if wide then
					wide(width)
				end
			end
		end
	end
	row:GetPropertyChangedSignal("AbsoluteSize"):Connect(see)
	see()
end

-- The title of a window on the plate that a skin made for it. hug: the plate becomes as wide as the words (a function hears the width).
-- A title that is wider than `room` gets smaller letters, down to those of a name, then dots.
function Core.heading(plate: GuiObject, words: string, o: { x: number, y: number?, room: number, color: any, outline: any?, bold: number?, hug: any? }): TextLabel
	local high, plan = plate.Size.Y.Offset, Core.style.fonts.title
	local row = make("Frame", { Name = "Row", BackgroundTransparency = 1, Position = UDim2.fromOffset(0, o.y or 0), Size = UDim2.fromOffset(0, high), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 4, Parent = plate }, { Core.pad(0, o.x, 0, o.x) })
	local label = make("TextLabel", {
		Name = "Title", Text = if plan.upper then words:upper() else words, FontFace = Core.font("title", true), TextSize = Core.textSize("title", "title"), TextColor3 = o.color, TextXAlignment = Enum.TextXAlignment.Left,
		Size = UDim2.fromOffset(0, high), AutomaticSize = Enum.AutomaticSize.X, Parent = row,
	})
	if o.outline or o.bold then
		Core.outline(o.outline or o.color, o.bold or 2.5).Parent = label
	end
	Core.squeeze(label, o.room, Core.textSize("lead", "title"))
	if o.hug then
		Core.hug(plate, row, if type(o.hug) == "function" then o.hug else nil)
	end
	return label
end

-- Words that shrink to fit: TextScaled with a largest and a smallest size. Roblox counts these two in pixels and not in
-- units (UIScale does not touch them), so they are written anew when the scale changes. Without that every fitted text
-- stays as small on a monitor as on a phone.
local fitted: { [UITextSizeConstraint]: { number } } = setmetatable({}, { __mode = "k" }) :: any
local function fitTo(limit: UITextSizeConstraint, scale: number)
	local size = fitted[limit]
	local at: Instance? = limit.Parent
	while at do -- a board of its own (Drawn.board) and the layer of the windows have a scale more
		local own = at:GetAttribute("Board")
		scale *= if type(own) == "number" then own else 1
		at = if at:IsA("LayerCollector") then nil else at.Parent
	end
	limit.MaxTextSize, limit.MinTextSize = math.max(1, math.floor(size[2] * scale + 0.5)), math.max(1, math.floor(size[1] * scale))
end
function Core.fitted(least: number, most: number): UITextSizeConstraint
	local limit = Instance.new("UITextSizeConstraint")
	fitted[limit] = { math.min(least, most), most }
	fitTo(limit, Core.device.scale)
	limit.AncestryChanged:Connect(function()
		if fitted[limit] and limit.Parent then
			fitTo(limit, Core.device.scale)
		end
	end)
	return limit
end

-- For signs in the world: a SurfaceGui or BillboardGui has no scale of its own, its words keep the size they were made with.
function Core.unscaled(gui: Instance)
	for _, limit in gui:GetDescendants() do
		if limit:IsA("UITextSizeConstraint") and fitted[limit] then
			fitTo(limit, 1)
			fitted[limit] = nil
		end
	end
end

-- An empty box for others: Core.box(200, 44, { … }) or with nil for "as wide as the parent".
function Core.box(width: number?, height: number?, props: Props?, children: { any }?): Frame
	local frame = make("Frame", {
		BackgroundTransparency = 1,
		Size = UDim2.new(if width then 0 else 1, width or 0, if height then 0 else 1, height or 0),
	}, children)
	for key, value in props or {} do
		put(frame, key, value)
	end
	return frame
end

--------------------------------------------------------------------------------------------------- motion

-- how: "quick" for answers to a finger, "soft" for things that slide, "lively" as bouncy as the style wants it
function Core.move(object: Instance, goal: Props, how: string?)
	if Core.device.calm then
		spr.stop(object)
		for key, value in goal do
			(object :: any)[key] = value
		end
	elseif how == "quick" then
		spr.target(object, 1, 9, goal)
	elseif how == "lively" then
		spr.target(object, Core.style.motion.damping, Core.style.motion.speed, goal)
	else
		spr.target(object, 1, Core.style.motion.speed, goal)
	end
end

-- Runs when all springs of the object have come to rest.
function Core.after(object: Instance, then_: () -> ())
	if Core.device.calm then
		task.defer(then_)
	else
		spr.completed(object, then_)
	end
end

-- The scale of an object. There is only one: two of them on the same object work against each other.
function Core.scaleOf(object: Instance): UIScale
	return object:FindFirstChildOfClass("UIScale") or make("UIScale", { Parent = object })
end

-- One short jump in size: for a number that changed, a button that was reached, a card that arrived.
function Core.pop(object: Instance, strength: number?)
	if Core.device.calm then
		return
	end
	local s = Core.scaleOf(object)
	s.Scale = 1 + (strength or 0.18)
	Core.move(s, { Scale = 1 }, "lively")
end

--------------------------------------------------------------------------------------------------- what a part can be told later

local setters: { [Instance]: (any) -> () } = setmetatable({}, { __mode = "k" }) :: any

function Core.settable<T>(object: T, set: (any) -> ()): T
	setters[object :: any] = set
	return object
end

-- UI.set(bar, 0.4)   UI.set(counter, 1250)   UI.set(button, { text = "Sold out", enabled = false })
function Core.set(object: Instance, value: any)
	local set = setters[object]
	if not set then
		error(`{object:GetFullName()} takes no value: it was not made by a part that can change.`, 2)
	end
	set(value)
end

--------------------------------------------------------------------------------------------------- neighbours

-- Sounds, MyData and others are used when the game has them. Nothing here breaks without them.
local found: { [string]: any } = {}
function Core.neighbour(name: string): any
	if found[name] == nil then
		local folder = script:FindFirstAncestor("Client")
		local module = folder and folder:FindFirstChild(name)
		found[name] = if module and module:IsA("ModuleScript") then (require :: any)(module) else false
	end
	return found[name] or nil
end
function Core.lend(name: string, value: any)
	found[name] = value
end

-- moment: press, open, close, buy, deny, gain, reward, tick, toggle. Which sound that is stands in the style.
function Core.sound(moment: string)
	local sounds = Core.neighbour("Sounds")
	local name = Core.style.sounds[moment]
	if sounds and name then
		sounds.play(name)
	end
end

-- Follows a value of the player: at once with what is known (old is nil then), then with every change. The function it
-- gives back ends that; with an object it ends when the object is destroyed.
function Core.follow(key: string, see: (any, any) -> (), as_long_as: Instance?): () -> ()
	local data = Core.neighbour("MyData")
	local stop = (if data then data.watch(key, see) else nil) or function() end
	if as_long_as then
		as_long_as.Destroying:Connect(stop)
	end
	return stop
end

--------------------------------------------------------------------------------------------------- layers and the screen

-- What is drawn larger than the HUD on large glass.
local LARGE = { Windows = true, Ask = true }
local WIDE, MOST = 817, 1.2 -- the width of a large window, and how much more than the HUD it may grow
local function glassFor(units: Vector2, small: boolean): number
	return if small then 1 else math.clamp(math.min(units.X * 0.8 / WIDE, units.Y * 0.62 / 328), 1, MOST)
end

-- Order from back to front. "Top" may reach into the top bar and keeps clear of Roblox's own buttons by itself.
local LAYERS = { Hud = 10, Bar = 11, Windows = 20, Notes = 30, Ask = 40, Cover = 90 }
local NAMES = { Hud = "HUD", Bar = "TopBar", Notes = "Notifications", Ask = "Dialogs" } -- as they stand in the Explorer
local layers: { [string]: ScreenGui } = {}
local listeners: { (Device) -> () } = {}

function Core.layer(name: string): ScreenGui
	local layer = layers[name]
	if not layer then
		layer = make("ScreenGui", {
			Name = NAMES[name] or name,
			DisplayOrder = LAYERS[name] or 15,
			ResetOnSpawn = false,
			ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
			ScreenInsets = if name == "Bar" then Enum.ScreenInsets.DeviceSafeInsets
				elseif name == "Cover" then Enum.ScreenInsets.None
				else Enum.ScreenInsets.CoreUISafeInsets,
		}, { make("UIScale", { Scale = Core.device.scale * (if LARGE[name] then Core.device.glass else 1) }) })
		layer:SetAttribute("Board", if LARGE[name] then Core.device.glass else 1)
		layer.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
		layers[name] = layer
	end
	return layer
end

-- The least height of a button in units: 44 points for a finger, whatever the scale of the screen is.
function Core.least(): number
	return if Core.device.input == "touch" then math.max(44, math.ceil(44 / Core.device.scale)) else 44
end

-- What a finger needs where the picture itself is small: 9 mm on the glass of a phone.
function Core.finger(): number
	return if Core.device.input == "touch" and Core.device.small then math.ceil(57.5 / Core.device.scale) else Core.least()
end

-- Where a thing at the lower edge can stand without lying under a thumb: its middle, and how wide it may be, in units.
-- Between the stick (left third) and the jump button on a phone; the middle everywhere else.
function Core.dock(): (number, number)
	local device = Core.device
	local wide = device.units.X
	if device.input == "touch" and device.small then
		local left, right = wide / 3 + 7, wide - 103 / device.scale
		return (left + right) / 2, right - left
	end
	return wide / 2, wide - 40
end

-- see(device) runs now and whenever the size of the screen, the kind of input or a wish of the player changes.
function Core.onDevice(see: (Device) -> ())
	table.insert(listeners, see)
	see(Core.device)
end

-- Phones (375 to 430 rows) 0.94 to 0.99, tablets about 1.3, 1080 rows 1.64, televisions a little more.
function Core.scaleFor(view: Vector2, large: boolean?): number
	local byHeight = 0.56 + view.Y / 1000
	local byWidth = view.X / 700 -- a narrow window shrinks everything instead of cutting it off
	return math.clamp(math.min(byHeight, byWidth) * (if large then 1.12 else 1), 0.7, 3)
end

local INPUT = { [Enum.PreferredInput.Touch] = "touch", [Enum.PreferredInput.Gamepad] = "gamepad" } :: { [any]: any }

local function read()
	local camera = Workspace.CurrentCamera
	local view = if camera then camera.ViewportSize else Core.device.view
	local scale = Core.scaleFor(view, GuiService.ViewportDisplaySize == Enum.DisplaySize.Large)
	-- a layer that is always there knows what is left beside the notch, the rounded corners and the top bar
	local notes = layers.Notes
	local safe = if notes and notes.AbsoluteSize.X > 0 then notes.AbsoluteSize else view - GuiService:GetGuiInset()
	local small = view.Y < 600
	local glass = glassFor(safe / scale, small)
	Core.device = {
		view = view,
		units = safe / scale,
		scale = scale,
		glass = glass,
		room = safe / scale / glass,
		small = small,
		input = INPUT[UserInputService.PreferredInput] or "mouse",
		calm = GuiService.ReducedMotionEnabled,
	}
	for name, layer in layers do
		local own = if LARGE[name] then glass else 1
		Core.scaleOf(layer).Scale = scale * own
		layer:SetAttribute("Board", own)
	end
	for limit in fitted do
		fitTo(limit, scale)
	end
	for _, see in listeners do
		task.spawn(see, Core.device)
	end
end

-- Somebody stands before a window, a question or a talk: nobody plays now. The touch buttons and the keys of Controls rest as long as
-- the attribute "WindowOpen" stands on the PlayerGui; other parts may look at it, too.
local reasons: { [string]: boolean } = {}
function Core.busy(why: string, is: boolean)
	reasons[why] = if is then true else nil
	local gui = Players.LocalPlayer:FindFirstChildOfClass("PlayerGui")
	if gui then
		gui:SetAttribute("WindowOpen", if next(reasons) then true else nil)
	end
end

local connected = false

-- Once, before anything else. The style is the table that rbx make writes from styles/<id>/ui.json.
function Core.start(style: Style)
	if Core.style == style and next(layers) then
		return -- the loading screen of a game may have done it already
	end
	Core.style = style
	table.clear(fonts)
	for _, layer in layers do
		layer:Destroy()
	end
	table.clear(layers)
	table.clear(listeners)
	Core.layer("Notes"):GetPropertyChangedSignal("AbsoluteSize"):Connect(read)
	read()
	if connected then
		return
	end
	connected = true
	local camera = Workspace.CurrentCamera
	if camera then
		camera:GetPropertyChangedSignal("ViewportSize"):Connect(read)
	end
	UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(read)
	GuiService:GetPropertyChangedSignal("ReducedMotionEnabled"):Connect(read)
	GuiService:GetPropertyChangedSignal("ViewportDisplaySize"):Connect(read)
end

return Core

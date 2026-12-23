--!strict
-- @part skin-note | look of the style "lantern": dark boards, one warm lamp from above, torn paper with typewriter words | needs interface-core
-- The functions and what they return are described in Skin.luau. Nothing here is round and nothing bounces.

local Core = require("../Core")
local Icons = require("../../Icons")
local make = Core.make

local Note = {}

local function shape(): any
	return Core.style.shape
end

-- Torn paper: a strip whose right end is cut into teeth of the ground behind it.
local function paper(frame: GuiObject, color: any)
	frame.BackgroundColor3 = Core.color(color)
	make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(2, 3), BlurRadius = UDim.new(0, 4), Transparency = 0.35, Parent = frame })
end

local function tape(parent: Instance, at: UDim2, turn: number)
	make("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = at, Size = UDim2.fromOffset(44, 15), Rotation = turn, BackgroundColor3 = "tape", BackgroundTransparency = 0.38, ZIndex = 6, Parent = parent })
end

function Note.button(base: GuiButton, color: Color3, height: number): any
	local dark = Core.light(color) < 0.12
	local face = make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = color, Parent = base }, { Core.corner(shape().small) })
	local line = Core.stroke(if dark then "line" else "ink", 1.5, "Inner", if dark then 0 else 0.35)
	line.Parent = face
	-- a thin light on the upper edge, where the lamp hits
	local glow = make("Frame", { Size = UDim2.new(1, 0, 0, 2), BackgroundColor3 = "light", BackgroundTransparency = if dark then 0.8 else 0.35, Parent = face })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	local ground = color
	return {
		content = content, text = Core.on(color),
		paint = function(now: Color3)
			ground, face.BackgroundColor3 = now, now
		end,
		down = function(is: boolean)
			Core.move(content, { Position = UDim2.fromOffset(0, if is then 2 else 0) }, "quick")
			Core.move(glow, { BackgroundTransparency = if is then 1 elseif dark then 0.8 else 0.35 }, "quick")
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = if is then ground:Lerp(Core.color("light"), 0.16) else ground }, "soft")
		end,
	}
end

-- No box at all: a sign in the dark and one word.
function Note.round(base: GuiButton, color: Color3, size: number): any
	if size < 48 then
		return Note.button(base, Core.color("plain"), size)
	end
	local ground = make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = "dark", BackgroundTransparency = 0.3, Parent = base }, { Core.corner(shape().small), Core.stroke("line", 1.5, "Inner", 0.2) })
	local lamp = make("Frame", { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(0.5, 0), Size = UDim2.new(1, -16, 0, 3), BackgroundColor3 = color, Parent = ground })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	return {
		content = content, text = Core.color("light"), label = Core.color("text"), labelOutline = Core.color("dark"), labelDown = -1, ground = Core.color("dark"),
		paint = function(now: Color3)
			lamp.BackgroundColor3 = now
		end,
		down = function(is: boolean)
			Core.move(content, { Position = UDim2.fromOffset(0, if is then 2 else 0) }, "quick")
		end,
		over = function(is: boolean)
			Core.move(ground, { BackgroundTransparency = if is then 0.05 else 0.3 }, "soft")
			Core.move(lamp, { Size = UDim2.new(1, if is then 0 else -16, 0, 3) }, "soft")
		end,
	}
end

function Note.window(frame: Frame, title: string, icon: string?): any
	local s = shape()
	make("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", ZIndex = 2, Parent = frame }, {
		Core.corner(s.corner), Core.stroke("line", s.stroke, "Inner"),
		make("UIShadow", { Color = "#000000", Offset = UDim2.fromOffset(0, 8), BlurRadius = UDim.new(0, 26), Transparency = 0.25 }),
		-- the lamp that hangs over the middle
		make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = "gold" }, {
			make("UIGradient", { Type = Enum.GradientType.Elliptical, Offset = Vector2.new(0, -0.62), Scale = 1.5, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.7), NumberSequenceKeypoint.new(0.45, 0.9), NumberSequenceKeypoint.new(1, 1) }) }),
		}),
	})
	-- boards: two seams run through the ground
	for _, y in { 0.36, 0.7 } do
		make("Frame", { Position = UDim2.new(0, 2, y, 0), Size = UDim2.new(1, -4, 0, 2), BackgroundColor3 = "#000000", BackgroundTransparency = 0.62, ZIndex = 2, Parent = frame })
	end
	local strip = make("Frame", { Name = "TitleBar", Position = UDim2.fromOffset(18, -16), Size = UDim2.fromOffset(180, 44), Rotation = -1.6, ZIndex = 5, Parent = frame })
	paper(strip, "note")
	tape(strip, UDim2.new(0, 8, 0, 4), -38)
	local row = make("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(0, 44), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 4, Parent = strip }, {
		Core.list("across", 9), Core.pad(0, 24, 0, 26), if icon then Icons.draw(icon, 24, Core.color("ink"), Core.color("bad")) else nil,
		make("TextLabel", { Name = "Title", Text = title, FontFace = Core.font("title"), TextSize = Core.textSize("title", "title"), TextColor3 = "ink", Size = UDim2.fromOffset(0, 40), AutomaticSize = Enum.AutomaticSize.X }),
	})
	Core.hug(strip, row)
	return {
		body = Core.box(nil, nil, { Name = "Content", Position = UDim2.fromOffset(16, 42), Size = UDim2.new(1, -32, 1, -56), Parent = frame }),
		close = { at = UDim2.new(1, -2, 0, 2), anchor = Vector2.new(1, 0), kind = "plain" },
	}
end

-- The thing stands in a small pool of light; rarity is a line at the left, as on a file.
function Note.card(frame: GuiObject, color: Color3?, bay: number?)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("line", 1.5, "Inner").Parent = frame
	if color then
		make("Frame", { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 2), Size = UDim2.new(1, -4, 0, bay or 58), BackgroundColor3 = "gold", ZIndex = 0, Parent = frame }, {
			make("UIGradient", { Type = Enum.GradientType.Elliptical, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.68), NumberSequenceKeypoint.new(0.95, 1), NumberSequenceKeypoint.new(1, 1) }) }),
		})
		make("Frame", { Size = UDim2.new(0, 4, 1, 0), BackgroundColor3 = color, Parent = frame })
	end
end

-- A dark strip that fades out to the right. It is there for the letters, not to be seen.
function Note.plate(frame: GuiObject): any
	frame.BackgroundColor3 = Core.color("dark")
	frame.BackgroundTransparency = 0.22
	Core.corner(shape().small).Parent = frame
	make("Frame", { Size = UDim2.new(0, 3, 1, 0), BackgroundColor3 = "main", Parent = frame })
	return { text = Core.color("light"), ground = Core.color("dark") }
end

function Note.track(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("dark")
	Core.stroke("line", 1.5).Parent = frame
	local fill = make("Frame", { Name = "Fill", BackgroundColor3 = color, Parent = frame }, { Core.fade(Color3.new(1, 1, 1), Color3.fromHex("C9C2B0")) })
	for i = 1, 9 do -- like the marks on a battery
		make("Frame", { Position = UDim2.new(i / 10, -1, 0, 0), Size = UDim2.new(0, 2, 1, 0), BackgroundColor3 = "dark", BackgroundTransparency = 0.25, ZIndex = 2, Parent = frame })
	end
	return { fill = fill, text = Core.color("light"), outline = Core.color("ink") }
end

function Note.banner(frame: GuiObject, color: Color3): any
	paper(frame, "note")
	frame.Rotation = -0.8
	make("Frame", { Size = UDim2.new(0, 6, 1, 0), BackgroundColor3 = color, Parent = frame })
	tape(frame, UDim2.new(1, -10, 0, 2), 34)
	return { text = Core.color("ink"), ground = Core.color("note") }
end

function Note.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("dark")
	Core.stroke("line", 1.5, "Inner").Parent = frame
end

function Note.tab(base: GuiButton, chosen: boolean): any
	base.BackgroundColor3, base.BackgroundTransparency = Core.color(if chosen then "note" else "card"), 0
	Core.stroke("line", 1.5, "Inner").Parent = base
	if chosen then
		make("Frame", { Size = UDim2.new(0, 5, 1, 0), BackgroundColor3 = "main", Parent = base })
	end
	return { text = Core.color(if chosen then "ink" else "text") }
end

return Note

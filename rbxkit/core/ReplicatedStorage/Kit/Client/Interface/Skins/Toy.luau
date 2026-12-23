--!strict
-- @part skin-toy | look of the style "sunny": thick dark outline, a solid edge below, studs, a tilted tab as title | needs interface-core
--
-- A skin draws the body of windows, buttons and plates. It never decides what a part does or where it stands.
-- Every skin has the same functions; Skins.luau says what each of them must return.

local Core = require("../Core")
local Icons = require("../../Icons")
local make = Core.make

local Toy = {}

local function shape(): any
	return Core.style.shape
end

-- Round studs in rows, like the top of a building brick. For short strips only: each stud is one object.
local function studs(parent: Instance, width: number, height: number, color: any, transparency: number)
	local step = 20
	local rows = math.max(1, math.floor(height / step))
	for row = 1, rows do
		for column = 1, math.min(14, math.floor(width / step)) do
			make("Frame", {
				Position = UDim2.fromOffset((column - 0.5) * step - 5, (row - 0.5) * (height / rows) - 5),
				Size = UDim2.fromOffset(10, 10), BackgroundColor3 = color, BackgroundTransparency = transparency, Parent = parent,
			}, { Core.corner(0.5) })
		end
	end
end

-- Seven layers: outline, dark edge, face with a fade, a light line inside, two slanted shines, icon, words with an outline.
function Toy.button(base: GuiButton, color: Color3, height: number): any
	local edge, radius = shape().edge, math.min(shape().corner, height * 0.34)
	local under = make("Frame", { Size = UDim2.fromScale(1, 1), Parent = base }, {
		Core.corner(radius), Core.stroke("ink", shape().stroke),
	})
	local face = make("Frame", { Size = UDim2.new(1, 0, 1, -edge), BackgroundColor3 = "light", ClipsDescendants = true, Parent = base }, {
		Core.corner(radius),
	})
	local fade = Core.fade("light", "light")
	fade.Parent = face
	local shine = {}
	for i, spot in { { 0.1, 9 }, { 0.19, 4 } } do
		shine[i] = make("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(spot[1], 6, 0.5, 0), Size = UDim2.new(0, spot[2], 2, 0),
			Rotation = 24, BackgroundColor3 = "#FFFFFF", BackgroundTransparency = 0.78, Parent = face,
		})
	end
	local line = make("Frame", { Position = UDim2.fromOffset(3, 3), Size = UDim2.new(1, -6, 1, -edge - 6), BackgroundTransparency = 1, Parent = base }, {
		Core.corner(math.max(4, radius - 3)), Core.stroke("#FFFFFF", 1.5, "Inner", 0.55),
	})
	local content = Core.box(nil, nil, { Name = "Content", Size = UDim2.new(1, 0, 1, -edge), ZIndex = 3, Parent = base })
	local function paint(now: Color3, off: boolean?)
		under.BackgroundColor3 = now:Lerp(Core.color("ink"), if off then 0.25 else 0.42)
		fade.Color = ColorSequence.new(if off then now else now:Lerp(Color3.new(1, 1, 1), 0.2), now)
		for _, part in shine do
			part.Visible = not off
		end
	end
	paint(color)
	return {
		content = content, text = Core.color("light"), outline = Core.color("ink"), paint = paint,
		down = function(is: boolean)
			local y = if is then edge - 1 else 0
			for _, part in { face, content, line } do
				local rest = if part == line then 3 else 0
				Core.move(part, { Position = UDim2.fromOffset(rest, rest + y) }, "quick")
			end
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = Core.color(if is then "#FFFFFF" else "light-4") }, "quick")
		end,
	}
end

function Toy.round(base: GuiButton, color: Color3, size: number): any
	return Toy.button(base, color, size)
end

function Toy.window(frame: Frame, title: string, icon: string?): any
	local s = shape()
	make("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", Parent = frame }, {
		Core.corner(s.corner + 4),
		Core.stroke("ink", s.stroke + 1),
		make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, 6), Spread = UDim2.fromOffset(s.stroke + 1, s.stroke + 1) }),
		make("Frame", { Position = UDim2.fromOffset(4, 4), Size = UDim2.new(1, -8, 1, -8), BackgroundTransparency = 1 }, {
			Core.corner(s.corner), Core.stroke("#FFFFFF", 2.5, "Inner"),
		}),
	})
	local tab = make("Frame", {
		Name = "TitleBar", Position = UDim2.fromOffset(-8, -14), Size = UDim2.fromOffset(160, 46), BackgroundColor3 = "main", Rotation = -1.5, ZIndex = 5, Parent = frame,
	}, {
		Core.corner(s.corner - 2), Core.stroke("ink", s.stroke + 0.5),
		make("UIShadow", { Color = "main-45", Offset = UDim2.fromOffset(0, 5), Spread = UDim2.fromOffset(s.stroke, s.stroke) }),
	})
	local pattern = Core.box(nil, nil, { ClipsDescendants = true, Parent = tab })
	local row = make("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(0, 46), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 2, Parent = tab }, {
		Core.list("across", 8), Core.pad(0, 20, 0, 14),
		if icon then Icons.draw(icon, 30, Core.color("second"), Core.color("gold"), Core.color("ink"), 1.5) else nil,
		make("TextLabel", {
			Name = "Title", Text = title, FontFace = Core.font("title"), TextSize = Core.textSize("title", "title"), TextColor3 = "light",
			Size = UDim2.fromOffset(0, 44), AutomaticSize = Enum.AutomaticSize.X,
		}, { Core.outline("ink", 2.5), make("UIShadow", { Mode = Enum.ApplyShadowMode.Text, Color = "ink", Offset = UDim2.fromOffset(0, 3) }) }),
	})
	Core.hug(tab, row, function(width)
		pattern:ClearAllChildren()
		studs(pattern, width, 46, "#FFFFFF", 0.86)
	end)
	return {
		body = Core.box(nil, nil, { Name = "Content", Position = UDim2.fromOffset(14, 44), Size = UDim2.new(1, -28, 1, -56), Parent = frame }),
		close = { at = UDim2.new(1, 10, 0, -14), anchor = Vector2.new(1, 0), kind = "bad" },
	}
end

function Toy.card(frame: GuiObject, color: Color3?, bay: number?)
	local high = bay or 58
	Core.corner(shape().corner - 2).Parent = frame
	frame.BackgroundColor3 = Core.color("card")
	Core.stroke("ink", shape().stroke - 0.5).Parent = frame
	if color then -- the rarity as a coloured upper part with studs and a light behind the thing
		local radius = UDim.new(0, shape().corner - 2)
		local top = make("Frame", { Size = UDim2.new(1, 0, 0, high), BackgroundColor3 = "#FFFFFF", ClipsDescendants = true, ZIndex = 0, Parent = frame }, {
			make("UICorner", { TopLeftRadius = radius, TopRightRadius = radius, BottomLeftRadius = UDim.new(), BottomRightRadius = UDim.new() }),
			make("UIGradient", { Type = Enum.GradientType.Radial, Scale = 0.9, Color = ColorSequence.new(color:Lerp(Color3.new(1, 1, 1), 0.45), color) }),
		})
		studs(top, 180, high, "#FFFFFF", 0.84)
	end
	return nil
end

-- A plate over the world: money, goal, time. Words on it are light with an outline.
function Toy.plate(frame: GuiObject): any
	frame.BackgroundColor3 = Core.color("dark")
	frame.BackgroundTransparency = 0.12
	Core.corner(0.5).Parent = frame
	Core.stroke("ink", shape().stroke - 0.5).Parent = frame
	return { text = Core.color("light"), outline = Core.color("ink"), ground = Core.color("dark") }
end

-- The empty track of a bar. Returns the frame whose width is the value.
function Toy.track(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("ink")
	Core.corner(0.5).Parent = frame
	Core.stroke("ink", 2.5).Parent = frame
	local fill = make("Frame", { Name = "Fill", Size = UDim2.fromScale(0, 1), BackgroundColor3 = "#FFFFFF", Parent = frame }, {
		Core.corner(0.5), Core.fade(color:Lerp(Color3.new(1, 1, 1), 0.25), color),
		make("Frame", { Position = UDim2.new(0, 5, 0.18, 0), Size = UDim2.new(1, -10, 0.2, 0), BackgroundColor3 = "#FFFFFF", BackgroundTransparency = 0.45 }, { Core.corner(0.5) }),
	})
	return { fill = fill, text = Core.color("light"), outline = Core.color("ink") }
end

-- A short message, a banner in the middle of the screen.
function Toy.banner(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("#FFFFFF")
	Core.fade(color:Lerp(Color3.new(1, 1, 1), 0.16), color).Parent = frame
	Core.corner(shape().corner).Parent = frame
	Core.stroke("ink", shape().stroke).Parent = frame
	make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, 5), Spread = UDim2.fromOffset(shape().stroke, shape().stroke), Parent = frame })
	return { text = Core.color("light"), outline = Core.color("ink") }
end

-- Search boxes, tracks of sliders and switches.
function Toy.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("ink", 2).Parent = frame
end

function Toy.tab(base: GuiButton, chosen: boolean): any
	base.BackgroundColor3 = Core.color(if chosen then "main" else "card")
	base.BackgroundTransparency = 0
	Core.corner(shape().small + 2).Parent = base
	Core.stroke("ink", shape().stroke - 0.5).Parent = base
	return { text = Core.color(if chosen then "light" else "text"), outline = if chosen then Core.color("ink") else nil }
end

return Toy

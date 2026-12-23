--!strict
-- @part skin-toy | look of the style "sunny": thick dark outline, a solid edge below, studs, a tilted tab as title | needs interface-core
--
-- A skin draws the body of windows, buttons and plates. It never decides what a part does or where it stands.
-- Every skin has the same functions; Skins.luau says what each of them must return.
-- The rule of this look: what one can press or has chosen stands out like a building brick, everything else lies flat.

local Core = require("../Core")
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
				Name = "Stud", Position = UDim2.fromOffset((column - 0.5) * step - 5, (row - 0.5) * (height / rows) - 5),
				Size = UDim2.fromOffset(10, 10), BackgroundColor3 = color, BackgroundTransparency = transparency, Parent = parent,
			}, { Core.corner(0.5) })
		end
	end
end

-- The solid edge below a brick: the same shape in a darker step, no blur.
local function brick(frame: GuiObject, color: Color3, deep: number, line: number): UIShadow
	return make("UIShadow", { Color = color:Lerp(Core.color("ink"), 0.75), Offset = UDim2.fromOffset(0, deep), Spread = UDim2.fromOffset(line, line), Parent = frame })
end

function Toy.button(base: GuiButton, color: Color3, height: number): any
	local edge, radius, wide = shape().edge, math.min(shape().corner, height * 0.32), shape().stroke
	local loud = Core.light(color) < 0.75
	local line = Core.stroke("ink", wide)
	local fade = Core.fade("light", "light")
	local face = make("Frame", { Name = "Plate", Position = UDim2.fromOffset(wide, wide), Size = UDim2.new(1, -2 * wide, 1, -2 * wide - edge), BackgroundColor3 = "light", Parent = base }, { Core.corner(radius), line, fade })
	local under = brick(face, Core.color("ink"), edge, wide)
	-- one light along the upper edge
	local shine = make("Frame", { Name = "Shine", Position = UDim2.new(0, radius * 0.7, 0, 4), Size = UDim2.new(1, -radius * 1.4, 0, 3), BackgroundColor3 = "#FFFFFF", BackgroundTransparency = 0.45, Parent = face }, { Core.corner(0.5) })
	local content = Core.box(nil, nil, { Name = "Content", Position = UDim2.fromOffset(wide, wide), Size = UDim2.new(1, -2 * wide, 1, -2 * wide - edge), ZIndex = 3, Parent = base })
	local function paint(now: Color3, off: boolean?)
		fade.Color = ColorSequence.new(if off then now else now:Lerp(Color3.new(1, 1, 1), 0.14), now)
		line.Color, line.Thickness = Core.color(if off then "edge" else "ink"), if off then 2 else wide
		under.Enabled, shine.Visible = not off, not off and Core.light(now) < 0.75
	end
	paint(color)
	return {
		content = content, text = Core.color(if loud then "light" else "text"), outline = if loud then Core.color("ink") else nil, offText = Core.color("text"), paint = paint,
		down = function(is: boolean)
			under.Offset = UDim2.fromOffset(0, if is then 0 else edge)
			for _, part in { face, content } do
				Core.move(part, { Position = UDim2.fromOffset(wide, if is then wide + edge else wide) }, "quick")
			end
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = Core.color(if is then "#FFFFFF" else "light-4") }, "quick")
		end,
	}
end

function Toy.round(base: GuiButton, color: Color3, size: number): any
	local look = Toy.button(base, color, size)
	look.whole = true
	return look
end

function Toy.window(frame: Frame, title: string, _icon: string?): any
	local s = shape()
	make("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", ZIndex = 2, Parent = frame }, {
		Core.corner(s.corner + 2), Core.stroke("ink", s.stroke + 1),
		make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, 5), Spread = UDim2.fromOffset(s.stroke + 1, s.stroke + 1) }),
	})
	local tab = make("Frame", { Name = "TitleBar", Position = UDim2.fromOffset(-7, -3), Size = UDim2.fromOffset(160, 47), BackgroundColor3 = "main", Rotation = -1.5, ZIndex = 5, Parent = frame }, {
		Core.corner(s.corner - 2), Core.stroke("ink", s.stroke),
		make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, 4), Spread = UDim2.fromOffset(s.stroke, s.stroke) }),
	})
	local pattern = Core.box(nil, nil, { Name = "Studs", ClipsDescendants = true, Parent = tab })
	Core.heading(tab, title, { x = 20, y = -1, room = frame.Size.X.Offset - 250, color = "light", outline = "ink", hug = function(width)
		pattern:ClearAllChildren()
		studs(pattern, width, 47, "#FFFFFF", 0.86)
	end })
	return { head = { text = Core.color("text"), ground = Core.color("paper") } }
end

function Toy.part(line: Frame)
	line.BackgroundColor3 = Core.color("ink")
end

-- Flat as long as it lies there, a brick as soon as it is chosen.
function Toy.place(under: GuiObject, o: any): any
	local radius = shape().corner - 2
	under.BackgroundTransparency = 1
	local tile = make("Frame", { Name = if o.chosen then "Chosen" else "Tile", Position = UDim2.fromOffset(2, 2), Size = UDim2.new(1, -4, 1, -7), BackgroundColor3 = if o.chosen then "card" else "paper-6", Parent = under }, { Core.corner(radius) })
	if o.chosen then
		Core.stroke("ink", shape().stroke).Parent = tile
		brick(tile, Core.color("ink"), 4, shape().stroke)
	end
	if o.bay then
		local ground = o.color or Core.color("portrait")
		local color = if o.locked then Core.color("line") else ground
		local top = make("Frame", { Name = "Bay", Position = UDim2.fromOffset(5, 5), Size = UDim2.new(1, -10, 0, o.bay - 6), BackgroundColor3 = color, ClipsDescendants = true, Parent = tile }, { Core.corner(radius - 4) })
		studs(top, 160, o.bay - 6, "#FFFFFF", 0.8)
	end
	return { text = Core.color("text"), soft = Core.color("soft") }
end

function Toy.card(frame: GuiObject, color: Color3?, bay: number?)
	Core.corner(shape().corner - 2).Parent = frame
	frame.BackgroundColor3 = Core.color("card")
	Core.stroke("ink", shape().stroke, "Inner").Parent = frame
	if color then
		local top = make("Frame", { Name = "Bay", Position = UDim2.fromOffset(7, 7), Size = UDim2.new(1, -14, 0, (bay or 58) - 7), BackgroundColor3 = color, ClipsDescendants = true, ZIndex = 0, Parent = frame }, { Core.corner(shape().corner - 8) })
		studs(top, 180, (bay or 58) - 7, "#FFFFFF", 0.8)
	end
end

-- A plate over the world: money, goal, time.
function Toy.plate(frame: GuiObject): any
	frame.BackgroundTransparency = 0
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(0.5).Parent = frame
	Core.stroke("ink", shape().stroke).Parent = frame
	brick(frame, Core.color("ink"), 3, shape().stroke)
	return { text = Core.color("text"), ground = Core.color("card") }
end

-- The empty track of a bar. Returns the frame whose width is the value.
function Toy.track(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("line")
	Core.corner(0.5).Parent = frame
	Core.stroke("ink", 2).Parent = frame
	local fill = make("Frame", { Name = "Fill", Size = UDim2.fromScale(0, 1), BackgroundColor3 = color, Parent = frame }, { Core.corner(0.5) })
	return { fill = fill, text = Core.color("light"), outline = Core.color("ink") }
end

function Toy.knob(frame: Frame)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(0.5).Parent = frame
	Core.stroke("ink", shape().stroke).Parent = frame
	brick(frame, Core.color("ink"), 2, shape().stroke)
end

-- A short message; large: the big word in the middle of the screen.
function Toy.banner(frame: GuiObject, _color: Color3, large: boolean?): any
	frame.BackgroundColor3 = Core.color(if large then "main" else "card")
	Core.corner(shape().corner).Parent = frame
	Core.stroke("ink", shape().stroke).Parent = frame
	brick(frame, Core.color("ink"), 4, shape().stroke)
	return if large then { text = Core.color("light"), outline = Core.color("ink"), ground = Core.color("main") } else { text = Core.color("text"), ground = Core.color("card") }
end

-- Search boxes and fields.
function Toy.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("ink", 2, "Inner").Parent = frame
end

function Toy.tab(base: GuiButton, chosen: boolean): any
	base.BackgroundColor3, base.BackgroundTransparency = Core.color(if chosen then "card" else "paper-6"), 0
	Core.corner(shape().small + 2).Parent = base
	if chosen then
		Core.stroke("ink", shape().stroke, "Inner").Parent = base
	end
	return { text = Core.color(if chosen then "text" else "soft") }
end

function Toy.best(frame: Frame): Color3
	frame.BackgroundColor3, frame.BackgroundTransparency = Core.color("ink"), 0
	Core.corner(0.5).Parent = frame
	return Core.color("light")
end

function Toy.tag(frame: Frame): Color3
	frame.BackgroundColor3 = Core.color("new")
	Core.corner(0.5).Parent = frame
	Core.stroke("ink", 2, "Inner").Parent = frame
	return Core.color("ink")
end

function Toy.face(frame: GuiObject)
	Core.corner(shape().corner - 4).Parent = frame
	Core.stroke("ink", shape().stroke).Parent = frame
end

function Toy.panel(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().corner + 2).Parent = frame
	Core.stroke("ink", shape().stroke + 1).Parent = frame
	brick(frame, Core.color("ink"), 5, shape().stroke + 1)
end

function Toy.name(frame: Frame): any
	frame.BackgroundColor3, frame.Rotation = Core.color("main"), -1.5
	Core.corner(shape().small).Parent = frame
	Core.stroke("ink", shape().stroke).Parent = frame
	return { text = Core.color("light"), outline = Core.color("ink") }
end

return Toy

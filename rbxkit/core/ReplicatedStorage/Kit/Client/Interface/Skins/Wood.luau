--!strict
-- @part skin-wood | look of the style "island": sailcloth in a wooden frame, a painted board on two ropes, round portholes | needs interface-core
-- The functions and what they return are described in Skin.luau.

local Core = require("../Core")
local Icons = require("../../Icons")
local make = Core.make

local Wood = {}

local function shape(): any
	return Core.style.shape
end

-- Two or three thin lines along a plank.
local function grain(parent: Instance, color: Color3, places: { number })
	for i, y in places do
		make("Frame", {
			Position = UDim2.new(if i % 2 == 0 then 0.22 else 0.04, 0, y, 0), Size = UDim2.new(if i % 2 == 0 then 0.7 else 0.55, 0, 0, 1.5),
			BackgroundColor3 = color, BackgroundTransparency = 0.72, Parent = parent,
		}, { Core.corner(0.5) })
	end
end

local function nail(parent: Instance, x: UDim, size: number, color: any)
	make("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(x.Scale, x.Offset, 0.5, 0), Size = UDim2.fromOffset(size, size),
		BackgroundColor3 = color, ZIndex = 3, Parent = parent,
	}, { Core.corner(0.5) })
end

function Wood.button(base: GuiButton, color: Color3, height: number): any
	local edge, radius = shape().edge, shape().small
	local under = make("Frame", { Size = UDim2.fromScale(1, 1), Parent = base }, { Core.corner(radius) })
	local face = make("Frame", { Size = UDim2.new(1, 0, 1, -edge), Parent = base }, { Core.corner(radius) })
	grain(face, Core.color("ink"), { 0.2, 0.76 })
	nail(face, UDim.new(0, 9), 5, "ink")
	nail(face, UDim.new(1, -9), 5, "ink")
	local content = Core.box(nil, nil, { Name = "Content", Size = UDim2.new(1, 0, 1, -edge), ZIndex = 3, Parent = base })
	local ground = color
	local function paint(now: Color3)
		ground = now
		face.BackgroundColor3, under.BackgroundColor3 = now, now:Lerp(Core.color("ink"), 0.45)
		for _, part in face:GetChildren() do
			if part.Name == "Nail" then
				(part :: Frame).BackgroundColor3 = now:Lerp(Core.color("ink"), 0.55)
			end
		end
	end
	paint(color)
	return {
		content = content, text = Core.on(color), paint = paint,
		down = function(is: boolean)
			for _, part in { face, content } do
				Core.move(part, { Position = UDim2.fromOffset(0, if is then edge - 1 else 0) }, "quick")
			end
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = if is then ground:Lerp(Color3.new(1, 1, 1), 0.12) else ground }, "quick")
		end,
	}
end

-- A porthole: rope ring outside, painted glass inside, the word on a paper tag below.
function Wood.round(base: GuiButton, color: Color3, size: number): any
	local ring = make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = "wood", Parent = base }, { Core.corner(0.5), Core.stroke("ink", 1.5, "Inner", 0.55) })
	local glass = make("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, -9, 1, -9), BackgroundColor3 = color, Parent = ring,
	}, { Core.corner(0.5), Core.stroke("light", 1.5, "Inner", 0.35) })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	return {
		content = content, text = Core.on(color), labelOutline = Core.color("ink"), label = Core.color("light"), labelDown = 3, ground = color,
		paint = function(now: Color3)
			glass.BackgroundColor3 = now
		end,
		down = function(is: boolean)
			Core.move(glass, { Size = UDim2.new(1, if is then -14 else -9, 1, if is then -14 else -9) }, "quick")
		end,
		over = function(is: boolean)
			Core.move(ring, { BackgroundColor3 = Core.color(if is then "gold" else "wood") }, "quick")
		end,
	}
end

function Wood.window(frame: Frame, title: string, icon: string?): any
	local s = shape()
	-- the ropes reach far over the top of the screen
	for _, side in { 0.32, 0.68 } do
		make("Frame", { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(side, 0, 0, 4), Size = UDim2.fromOffset(5, 420), BackgroundColor3 = "rope", ZIndex = 1, Parent = frame }, {
			Core.stroke("ink", 1, "Outer", 0.45),
		})
	end
	make("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", ZIndex = 2, Parent = frame }, {
		Core.corner(s.corner), Core.stroke("wood", s.stroke),
		make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, 7), Spread = UDim2.fromOffset(s.stroke, s.stroke), BlurRadius = UDim.new(0, 10), Transparency = 0.55 }),
		make("Frame", { Position = UDim2.fromOffset(6, 6), Size = UDim2.new(1, -12, 1, -12), BackgroundTransparency = 1 }, { Core.corner(s.corner - 3), Core.stitch("line", 2, 9) }),
	})
	local board = make("Frame", { Name = "TitleBar", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, -20), Size = UDim2.fromOffset(200, 48), BackgroundColor3 = "main", ZIndex = 5, Parent = frame }, {
		Core.corner(6), Core.stroke("main-35", 2.5),
		make("UIShadow", { Color = "main-55", Offset = UDim2.fromOffset(0, 5), Spread = UDim2.fromOffset(2, 2) }),
	})
	grain(board, Core.color("ink"), { 0.16, 0.5, 0.84 })
	nail(board, UDim.new(0, 11), 7, "gold")
	nail(board, UDim.new(1, -11), 7, "gold")
	local row = make("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(0, 48), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 4, Parent = board }, {
		Core.list("across", 10), Core.pad(0, 32), if icon then Icons.draw(icon, 28, Core.color("light"), Core.color("gold")) else nil,
		make("TextLabel", {
			Name = "Title", Text = title, FontFace = Core.font("title"), TextSize = Core.textSize("title", "title"), TextColor3 = "light", Size = UDim2.fromOffset(0, 46), AutomaticSize = Enum.AutomaticSize.X,
		}, { Core.outline("light", 1) }), -- the painted letters are thin, a line in their own colour makes them bolder
	})
	Core.hug(board, row)
	return {
		body = Core.box(nil, nil, { Name = "Content", Position = UDim2.fromOffset(16, 44), Size = UDim2.new(1, -32, 1, -60), Parent = frame }),
		close = { at = UDim2.new(1, 12, 0, -14), anchor = Vector2.new(1, 0), kind = "second" },
	}
end

-- The thing lies in a round window in the colour of its rarity.
function Wood.card(frame: GuiObject, color: Color3?, bay: number?)
	local high = (bay or 58) - 4
	Core.corner(shape().small).Parent = frame
	frame.BackgroundColor3 = Core.color("card")
	Core.stroke("line", 2, "Inner").Parent = frame
	if color then
		make("Frame", { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 3), Size = UDim2.fromOffset(high, high), BackgroundColor3 = color, BackgroundTransparency = 0.45, ZIndex = 0, Parent = frame }, {
			Core.corner(0.5), Core.stroke(color, 2.5, "Inner"),
		})
	end
end

function Wood.plate(frame: GuiObject): any
	frame.BackgroundColor3 = Core.color("wood")
	frame.BackgroundTransparency = 0
	Core.corner(shape().small).Parent = frame
	Core.stroke("wood-45", 2.5).Parent = frame
	grain(frame, Core.color("ink"), { 0.18, 0.8 })
	return { text = Core.color("light"), outline = Core.color("wood-65"), ground = Core.color("wood") }
end

function Wood.track(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("dark")
	Core.corner(0.5).Parent = frame
	Core.stroke("wood", 2.5).Parent = frame
	local fill = make("Frame", { Name = "Fill", BackgroundColor3 = color, Parent = frame }, {
		Core.corner(0.5),
		make("Frame", { AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -4, 0.5, 0), Size = UDim2.new(0, 3, 0.55, 0), BackgroundColor3 = "light", BackgroundTransparency = 0.25 }, { Core.corner(0.5) }),
	})
	return { fill = fill, text = Core.color("light"), outline = Core.color("ink") }
end

-- A strip of cloth, sewn at the edge, the colour of the message at its left end.
function Wood.banner(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = color
	Core.corner(shape().small).Parent = frame
	Core.stroke(color:Lerp(Core.color("ink"), 0.5), 2.5).Parent = frame
	make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, 4), BlurRadius = UDim.new(0, 6), Transparency = 0.6, Parent = frame })
	make("Frame", { Position = UDim2.fromOffset(4, 4), Size = UDim2.new(1, -8, 1, -8), BackgroundTransparency = 1, Parent = frame }, { Core.corner(shape().small - 2), Core.stitch(Core.on(color), 1.5, 8) })
	return { text = Core.on(color) }
end

function Wood.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("wood", 2.5, "Inner").Parent = frame
end

function Wood.tab(base: GuiButton, chosen: boolean): any
	local ground = Core.color(if chosen then "main" else "sand")
	base.BackgroundColor3, base.BackgroundTransparency = ground, 0
	Core.corner(shape().small).Parent = base
	Core.stroke(ground:Lerp(Core.color("ink"), 0.4), 2, "Inner").Parent = base
	grain(base, Core.color("ink"), { 0.2, 0.8 })
	return { text = Core.on(ground) }
end

return Wood

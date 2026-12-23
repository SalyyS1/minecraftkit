--!strict
-- @part skin-wood | look of the style "island": sailcloth in a wooden frame, a painted board on two ropes, round portholes | needs interface-core
-- The functions and what they return are described in Skin.luau.

local Core = require("../Core")
local make = Core.make

local Wood = {}

local function shape(): any
	return Core.style.shape
end

-- Two or three thin lines along a plank.
local function grain(parent: Instance, places: { number })
	for i, y in places do
		make("Frame", {
			Name = "Grain", Position = UDim2.new(if i % 2 == 0 then 0.22 else 0.04, 0, y, 0), Size = UDim2.new(if i % 2 == 0 then 0.7 else 0.55, 0, 0, 1.5),
			BackgroundColor3 = "ink", BackgroundTransparency = 0.8, Parent = parent,
		}, { Core.corner(0.5) })
	end
end

local function nail(parent: Instance, x: UDim, size: number, color: any)
	make("Frame", {
		Name = "Nail", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(x.Scale, x.Offset, 0.5, 0), Size = UDim2.fromOffset(size, size),
		BackgroundColor3 = color, ZIndex = 3, Parent = parent,
	}, { Core.corner(0.5) })
end

local function shadow(deep: number, spread: number): any
	return make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, deep), Spread = UDim2.fromOffset(spread, spread), Transparency = 0.6 })
end

-- A painted plank: one colour, a darker lower lip, a nail at each end when it is wide enough.
function Wood.button(base: GuiButton, color: Color3, height: number): any
	local edge, radius = shape().edge, shape().small
	local wide = base.Size.X.Scale > 0 or base.Size.X.Offset > 110
	local under = make("Frame", { Name = "Lip", Position = UDim2.fromOffset(1, 1), Size = UDim2.new(1, -2, 1, -2), Parent = base }, { Core.corner(radius) })
	local line = Core.stroke("ink", 1.5, "Inner", 0.35)
	local face = make("Frame", { Name = "Plate", Position = UDim2.fromOffset(1, 1), Size = UDim2.new(1, -2, 1, -2 - edge), Parent = base }, { Core.corner(radius), line })
	local nails = Core.box(nil, nil, { Name = "Nails", Parent = face })
	if wide then
		grain(nails, { 0.2, 0.76 })
		nail(nails, UDim.new(0, 10), 5, "ink")
		nail(nails, UDim.new(1, -10), 5, "ink")
	end
	local content = Core.box(nil, nil, { Name = "Content", Size = UDim2.new(1, 0, 1, -edge), ZIndex = 5, Parent = base })
	local ground = color
	local function paint(now: Color3, off: boolean?)
		ground = now
		face.BackgroundColor3, under.BackgroundColor3 = now, now:Lerp(Core.color("ink"), if off then 0 else 0.45)
		line.Color, line.Transparency = Core.color(if off then "edge" else "ink"), if off then 0 else 0.35
		nails.Visible = not off
	end
	paint(color)
	return {
		content = content, text = Core.on(color), offText = Core.color("text"), paint = paint,
		down = function(is: boolean)
			Core.move(face, { Position = UDim2.fromOffset(1, if is then edge else 1) }, "quick")
			Core.move(content, { Position = UDim2.fromOffset(0, if is then edge - 1 else 0) }, "quick")
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = if is then ground:Lerp(Color3.new(1, 1, 1), 0.12) else ground }, "quick")
		end,
	}
end

-- A porthole: a wooden ring, sea glass inside, the word on a paper tag below.
function Wood.round(base: GuiButton, color: Color3, size: number): any
	if size < 48 then
		return Wood.button(base, color, size)
	end
	local ring = make("Frame", { Name = "Ring", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "wood", Parent = base }, { Core.corner(0.5), Core.stroke("ink", 1.5, "Inner", 0.35), shadow(4, 0) })
	local glass = make("Frame", {
		Name = "Glass", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, -10, 1, -10), BackgroundColor3 = "main", Parent = ring,
	}, { Core.corner(0.5) })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	return {
		content = content, text = Core.color("light"), a = "light", b = "gold", label = Core.color("text"), tag = Core.color("card"), ground = Core.color("main"),
		paint = function() end,
		down = function(is: boolean)
			Core.move(glass, { Size = UDim2.new(1, if is then -16 else -10, 1, if is then -16 else -10) }, "quick")
		end,
		over = function(is: boolean)
			Core.move(ring, { BackgroundColor3 = Core.color(if is then "gold" else "wood") }, "quick")
		end,
	}
end

local function rope(parent: Instance, side: UDim, long: number)
	make("Frame", { Name = "Rope", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(side.Scale, side.Offset, 0, 6), Size = UDim2.fromOffset(5, long), BackgroundColor3 = "rope", ZIndex = 1, Parent = parent }, { Core.stroke("ink", 1, "Outer", 0.45) })
end

function Wood.window(frame: Frame, title: string, _icon: string?): any
	local s = shape()
	make("Frame", { Name = "Background", Position = UDim2.fromOffset(0, 8), Size = UDim2.new(1, 0, 1, -8), BackgroundColor3 = "paper", ZIndex = 2, Parent = frame }, {
		Core.corner(s.corner), Core.stroke("wood", s.stroke), shadow(5, s.stroke),
		make("Frame", { Name = "Seam", Position = UDim2.fromOffset(5, 5), Size = UDim2.new(1, -10, 1, -10), BackgroundTransparency = 1 }, { Core.corner(s.corner - 3), Core.stitch("line", 2, 9) }),
	})
	-- the board hangs over the frame, its ropes reach over the top of the screen
	local board = make("Frame", { Name = "TitleBar", Position = UDim2.fromOffset(10, -2), Size = UDim2.fromOffset(200, 49), BackgroundColor3 = "main", ZIndex = 5, Parent = frame }, { Core.corner(6), Core.stroke("ink", 1.5, "Inner", 0.35), shadow(4, 0) })
	rope(board, UDim.new(0, 20), 300)
	rope(board, UDim.new(1, -20), 300)
	grain(board, { 0.14, 0.5, 0.86 })
	nail(board, UDim.new(0, 9), 6, "gold")
	nail(board, UDim.new(1, -9), 6, "gold")
	Core.heading(board, title, { x = 26, room = frame.Size.X.Offset - 260, color = "light", bold = 1, hug = true }) -- the painted letters are thin
	return { head = { text = Core.color("text"), ground = Core.color("paper") } }
end

-- A seam in the cloth.
function Wood.part(line: Frame)
	line.BackgroundColor3 = Core.color("line")
	Core.dashes(line, 9)
end

-- The thing lies behind a porthole; the chosen one on a sheet of its own.
function Wood.place(under: GuiObject, o: any): any
	if o.chosen then
		make("Frame", { Name = "Chosen", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "card", Parent = under }, {
			Core.corner(shape().small), Core.stroke("wood", 2.5, "Inner"), shadow(3, 0),
		})
	end
	if o.bay then
		local side = o.bay - 8
		make("Frame", { Name = "Glass", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 6), Size = UDim2.fromOffset(side, side), BackgroundColor3 = o.color or "portrait", BackgroundTransparency = if o.locked then 0.6 else 0, Parent = under }, {
			Core.corner(0.5), Core.stroke(if o.locked then "edge" else "wood", 3, "Inner"),
		})
	end
	return { text = Core.color("text"), soft = Core.color("soft") }
end

function Wood.card(frame: GuiObject, color: Color3?, bay: number?)
	local high = (bay or 58) - 4
	Core.corner(shape().small).Parent = frame
	frame.BackgroundColor3 = Core.color("card")
	Core.stroke("edge", 1.5, "Inner").Parent = frame
	if color then
		make("Frame", { Name = "Glass", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 5), Size = UDim2.fromOffset(high, high), BackgroundColor3 = color, ZIndex = 0, Parent = frame }, {
			Core.corner(0.5), Core.stroke("wood", 3, "Inner"),
		})
	end
end

function Wood.plate(frame: GuiObject): any
	frame.BackgroundTransparency = 0
	frame.BackgroundColor3 = Core.color("wood")
	Core.corner(shape().small).Parent = frame
	Core.stroke("ink", 1.5, "Inner", 0.35).Parent = frame
	shadow(4, 0).Parent = frame
	return { text = Core.color("light"), ground = Core.color("wood"), a = "light", b = "gold" }
end

function Wood.track(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("line")
	Core.corner(0.5).Parent = frame
	Core.stroke("ink", 1.5, "Inner", 0.6).Parent = frame
	return { fill = make("Frame", { Name = "Fill", BackgroundColor3 = color, Parent = frame }, { Core.corner(0.5) }), text = Core.color("light"), outline = Core.color("ink") }
end

-- A float of a fishing net.
function Wood.knob(frame: Frame)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(0.5).Parent = frame
	Core.stroke("wood", 3).Parent = frame
end

-- A strip of cloth, sewn at the edge; large: the painted board.
function Wood.banner(frame: GuiObject, _color: Color3, large: boolean?): any
	frame.BackgroundColor3 = Core.color(if large then "main" else "card")
	Core.corner(shape().small).Parent = frame
	Core.stroke(if large then "ink" else "wood", if large then 1.5 else 2.5, "Inner", if large then 0.35 else 0).Parent = frame
	shadow(4, 0).Parent = frame
	if large then
		grain(frame, { 0.14, 0.5, 0.86 })
		return { text = Core.color("light"), ground = Core.color("main") }
	end
	return { text = Core.color("text"), ground = Core.color("card") }
end

function Wood.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("wood", 2.5, "Inner").Parent = frame
end

function Wood.tab(base: GuiButton, chosen: boolean): any
	base.BackgroundColor3, base.BackgroundTransparency = Core.color(if chosen then "card" else "off"), 0
	Core.corner(shape().small).Parent = base
	Core.stroke(if chosen then "wood" else "edge", if chosen then 2.5 else 1.5, "Inner").Parent = base
	return { text = if chosen then Core.color("text") else Core.legible("soft", "off") }
end

function Wood.best(frame: Frame): Color3
	frame.BackgroundColor3, frame.BackgroundTransparency = Core.color("main"), 0
	Core.corner(5).Parent = frame
	return Core.color("light")
end

-- A paper tag on a string.
function Wood.tag(frame: Frame): Color3
	frame.BackgroundColor3 = Core.color("new")
	Core.corner(4).Parent = frame
	Core.stroke("ink", 1.5, "Inner", 0.35).Parent = frame
	return Core.color("ink")
end

function Wood.face(frame: GuiObject)
	Core.corner(shape().small).Parent = frame
	Core.stroke("wood", 3.5).Parent = frame
end

function Wood.panel(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("paper")
	Core.corner(shape().corner).Parent = frame
	Core.stroke("wood", shape().stroke).Parent = frame
	shadow(5, shape().stroke).Parent = frame
	make("Frame", { Name = "Seam", Position = UDim2.fromOffset(5, 5), Size = UDim2.new(1, -10, 1, -10), BackgroundTransparency = 1, ZIndex = 0, Parent = frame }, { Core.corner(shape().corner - 3), Core.stitch("line", 2, 9) })
end

function Wood.name(frame: Frame): any
	frame.BackgroundColor3 = Core.color("main")
	Core.corner(5).Parent = frame
	Core.stroke("ink", 1.5, "Inner", 0.35).Parent = frame
	grain(frame, { 0.2, 0.8 })
	return { text = Core.color("light") }
end

return Wood

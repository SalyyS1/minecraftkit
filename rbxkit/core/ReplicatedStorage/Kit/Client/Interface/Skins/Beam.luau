--!strict
-- @part skin-beam | look of the style "hearth": one piece of carpentry, a beam over parchment, things on a shelf, the chosen one on a light card | needs interface-core, pictures
-- The functions and what they return are described in Skin.luau.
--
-- One light from above: every plate has an upper edge that is a little lighter and a lower lip that is a little darker. The timber is drawn
-- from three steps and some grain; who has uploaded the pictures hearth/beam, hearth/shelf and hearth/name sees those instead.

local Core = require("../Core")
local Pictures = require("../../Pictures")
local make = Core.make

local Beam = {}
Beam.SHELF = 14 -- so far below the pictures the names begin

local function shape(): any
	return Core.style.shape
end

local function key(at: number, color: Color3): ColorSequenceKeypoint
	return ColorSequenceKeypoint.new(at, color)
end

-- Upper edge, face, lower lip.
local function lit(color: Color3): ColorSequence
	local up, low = color:Lerp(Color3.new(1, 1, 1), if Core.light(color) > 0.5 then 0.6 else 0.16), color:Lerp(Core.color("ink"), if Core.light(color) > 0.5 then 0.14 else 0.26)
	return ColorSequence.new({ key(0, up), key(0.045, up), key(0.055, color), key(0.915, color), key(0.925, low), key(1, low) })
end

-- shade = 3 when it lies on a surface, 5 when it stands before the world.
local function shadow(deep: number, spread: number?): any
	return make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, deep), Spread = UDim2.fromOffset(spread or 2, spread or 2), Transparency = 0.5 })
end

-- A piece of timber as large as its parent.
local GRAIN = { { 0.03, 0.3, 0.42 }, { 0.36, 0.44, 0.6 }, { 0.1, 0.66, 0.5 }, { 0.68, 0.24, 0.26 } }
local function timber(parent: Instance, picture: string, corner: number)
	local address = Pictures.get("hearth/" .. picture)
	if address then
		make("ImageLabel", { Name = "Timber", Size = UDim2.fromScale(1, 1), Image = address, ScaleType = Enum.ScaleType.Stretch, Parent = parent }, { Core.corner(corner) })
		return
	end
	local wood, ink = Core.color("wood"), Core.color("ink")
	local edge, foot = wood:Lerp(Core.color("light"), 0.26), wood:Lerp(ink, 0.55)
	local board = make("Frame", { Name = "Timber", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "#FFFFFF", Parent = parent }, {
		Core.corner(corner),
		make("UIGradient", { Rotation = 90, Color = ColorSequence.new({ key(0, edge), key(0.05, edge), key(0.06, wood:Lerp(Core.color("light"), 0.08)), key(0.91, wood:Lerp(ink, 0.12)), key(0.92, foot), key(1, foot) }) }),
	})
	if picture ~= "shelf" then
		for _, line in GRAIN do
			make("Frame", { Name = "Grain", Position = UDim2.fromScale(line[1], line[2]), Size = UDim2.new(line[3], 0, 0, 1.5), BackgroundColor3 = "ink", BackgroundTransparency = 0.84, Parent = board }, { Core.corner(0.5) })
		end
	end
end

function Beam.button(base: GuiButton, color: Color3, height: number): any
	local edge = shape().edge
	local under = shadow(edge)
	local line = Core.stroke("ink", 2)
	local fade = make("UIGradient", { Rotation = 90, Color = lit(color) })
	local face = make("Frame", { Name = "Plate", Position = UDim2.fromOffset(2, 2), Size = UDim2.new(1, -4, 1, -4 - edge), BackgroundColor3 = "#FFFFFF", Parent = base }, { Core.corner(shape().small), line, under, fade })
	local content = Core.box(nil, nil, { Name = "Content", Position = UDim2.fromOffset(2, 1), Size = UDim2.new(1, -4, 1, -4 - edge), ZIndex = 5, Parent = base })
	return {
		content = content, text = Core.on(color), offText = Core.color("text"),
		paint = function(now: Color3, off: boolean?)
			fade.Color = if off then ColorSequence.new(now) else lit(now)
			line.Color, under.Enabled = Core.color(if off then "edge" else "ink"), not off
		end,
		down = function(is: boolean)
			under.Transparency = if is then 1 else 0.5
			Core.move(face, { Position = UDim2.fromOffset(2, if is then 2 + edge else 2) }, "quick")
			Core.move(content, { Position = UDim2.fromOffset(2, if is then 1 + edge else 1) }, "quick")
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = Core.color(if is then "#FFFFFF" else "#F4F1EA") }, "quick")
		end,
	}
end

function Beam.round(base: GuiButton, color: Color3, height: number): any
	local look = Beam.button(base, color, height)
	look.whole = true -- the word stands inside the plate
	return look
end

function Beam.window(frame: Frame, title: string, _icon: string?): any
	local s = shape()
	make("Frame", { Name = "Background", Position = UDim2.fromOffset(0, 20), Size = UDim2.new(1, 0, 1, -20), BackgroundColor3 = "paper", ZIndex = 2, Parent = frame }, { Core.corner(s.corner), Core.stroke("ink", s.stroke), shadow(5, s.stroke) })
	local beam = make("Frame", { Name = "TitleBar", Position = UDim2.fromOffset(-6, 0), Size = UDim2.new(1, 12, 0, Core.HEAD), BackgroundColor3 = "wood", ZIndex = 5, Parent = frame }, { Core.corner(s.small), Core.stroke("ink", s.stroke), shadow(3, s.stroke) })
	timber(beam, "beam", s.small)
	Core.heading(beam, title, { x = 19, y = -1, room = frame.Size.X.Offset - 210, color = "light" })
	return { head = { text = Core.color("light"), ground = Core.color("wood") } }
end

-- What stands between the list and the chosen thing.
function Beam.part(line: Frame)
	line.BackgroundColor3 = Core.color("ink")
end

function Beam.place(under: GuiObject, o: any): any
	if o.chosen then
		make("Frame", { Name = "Chosen", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "card", Parent = under }, { Core.corner(shape().small), Core.stroke("ink", 2, "Inner") })
	end
	return { text = Core.color("text"), soft = Core.color("soft") }
end

-- The board on which a row of things stands. Its upper edge is the lower edge of the pictures.
function Beam.shelf(row: Frame)
	make("Frame", { Name = "Shade", Position = UDim2.new(0, 0, 0, 13), Size = UDim2.new(1, 0, 0, 5), BackgroundColor3 = "ink", BackgroundTransparency = 0.78, Parent = row })
	local board = make("Frame", { Name = "Shelf", Position = UDim2.fromOffset(0, -1), Size = UDim2.new(1, 0, 0, 12), BackgroundColor3 = "wood", Parent = row }, { Core.corner(2), Core.stroke("ink", 2) })
	timber(board, "shelf", 2)
end

function Beam.card(frame: GuiObject, _color: Color3?, _bay: number?)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("ink", 2, "Inner").Parent = frame
end

function Beam.plate(frame: GuiObject): any
	frame.BackgroundTransparency = 0
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("ink", 2).Parent = frame
	shadow(5).Parent = frame
	return { text = Core.color("text"), ground = Core.color("card") }
end

function Beam.track(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("line")
	Core.corner(4).Parent = frame
	return { fill = make("Frame", { Name = "Fill", BackgroundColor3 = color, Parent = frame }, { Core.corner(4) }), text = Core.color("light"), outline = Core.color("ink") }
end

function Beam.knob(frame: Frame)
	Core.corner(0.5).Parent = frame
	Core.stroke("ink", 2).Parent = frame
	frame.BackgroundColor3 = Color3.new(1, 1, 1)
	make("UIGradient", { Rotation = 90, Color = ColorSequence.new({ key(0, Color3.fromHex("#D9905F")), key(0.5, Color3.fromHex("#B56B3F")), key(1, Color3.fromHex("#8A4A28")) }), Parent = frame })
end

-- A message is a piece of parchment; the big word of a moment is a beam.
function Beam.banner(frame: GuiObject, _color: Color3, large: boolean?): any
	Core.corner(shape().small).Parent = frame
	Core.stroke("ink", if large then shape().stroke else 2).Parent = frame
	shadow(5, if large then 3 else 2).Parent = frame
	if large then
		frame.BackgroundColor3 = Core.color("wood")
		timber(frame, "name", shape().small)
		return { text = Core.color("light"), ground = Core.color("wood") }
	end
	frame.BackgroundColor3 = Core.color("card")
	return { text = Core.color("text"), ground = Core.color("card") }
end

function Beam.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("ink", 2, "Inner").Parent = frame
end

function Beam.tab(base: GuiButton, chosen: boolean): any
	base.BackgroundColor3, base.BackgroundTransparency = Core.color(if chosen then "card" else "off"), 0
	Core.corner(shape().small).Parent = base
	Core.stroke(if chosen then "ink" else "edge", 2, "Inner").Parent = base
	return { text = if chosen then Core.color("text") else Core.legible("soft", "off") }
end

-- The better value of a comparison.
function Beam.best(frame: Frame): Color3
	frame.BackgroundColor3, frame.BackgroundTransparency = Core.color("ink"), 0
	Core.corner(5).Parent = frame
	return Core.color("light")
end

-- The word "New".
function Beam.tag(frame: Frame): Color3
	frame.BackgroundColor3 = Core.color("new")
	Core.corner(5).Parent = frame
	Core.stroke("ink", 2, "Inner").Parent = frame
	return Core.color("ink")
end

-- The ground behind a face.
function Beam.face(frame: GuiObject)
	Core.corner(shape().small).Parent = frame
	Core.stroke("ink", 2).Parent = frame
end

function Beam.panel(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("paper")
	Core.corner(shape().corner).Parent = frame
	Core.stroke("ink", shape().stroke).Parent = frame
	shadow(5, shape().stroke).Parent = frame
end

-- The plate with the name of who speaks.
function Beam.name(frame: Frame): any
	frame.BackgroundColor3 = Core.color("wood")
	Core.corner(4).Parent = frame
	Core.stroke("ink", 2).Parent = frame
	timber(frame, "name", 4)
	return { text = Core.color("light") }
end

return Beam

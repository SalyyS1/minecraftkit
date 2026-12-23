--!strict
-- @part skin-note | look of the style "lantern": dark boards, one warm lamp from above, torn paper with typewriter words | needs interface-core
-- The functions and what they return are described in Skin.luau. Nothing here is round and nothing bounces.
-- The rule of this look: what is chosen or said is written on paper, everything else lies in the dark.

local Core = require("../Core")
local make = Core.make

local Note = {}

local function shape(): any
	return Core.style.shape
end

local function paper(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("note")
	make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, 3), BlurRadius = UDim.new(0, 0), Transparency = 0.45, Parent = frame })
end

local function tape(parent: Instance, at: UDim2, turn: number)
	make("Frame", { Name = "Tape", AnchorPoint = Vector2.new(0.5, 0.5), Position = at, Size = UDim2.fromOffset(40, 14), Rotation = turn, BackgroundColor3 = "tape", BackgroundTransparency = 0.38, ZIndex = 6, Parent = parent })
end

-- A pool of lamp light: strongest at its upper middle.
local function lamp(strength: number, wide: number?): any
	return make("UIGradient", { Type = Enum.GradientType.Elliptical, Scale = wide or 1, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1 - strength), NumberSequenceKeypoint.new(0.95, 1), NumberSequenceKeypoint.new(1, 1) }) })
end

function Note.button(base: GuiButton, color: Color3, _height: number): any
	local dark = Core.light(color) < 0.12
	local face = make("Frame", { Name = "Plate", Size = UDim2.fromScale(1, 1), BackgroundColor3 = color, Parent = base }, { Core.corner(shape().small) })
	local line = Core.stroke(if dark then "soft" else "ink", 1.5, "Inner", if dark then 0.35 else 0.35)
	line.Parent = face
	-- a thin light on the upper edge, where the lamp hits
	local glow = make("Frame", { Name = "Light", Size = UDim2.new(1, 0, 0, 2), BackgroundColor3 = "light", BackgroundTransparency = if dark then 0.6 else 0.35, Parent = face })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	local ground = color
	return {
		content = content, text = Core.on(color), offText = Core.color("soft"),
		paint = function(now: Color3, off: boolean?)
			ground, face.BackgroundColor3 = now, now
			line.Color, line.Transparency = Core.color(if off then "edge" elseif Core.light(now) < 0.12 then "soft" else "ink"), if off then 0 else 0.35
			glow.Visible = not off
		end,
		down = function(is: boolean)
			Core.move(content, { Position = UDim2.fromOffset(0, if is then 2 else 0) }, "quick")
			Core.move(glow, { BackgroundTransparency = if is then 1 elseif dark then 0.6 else 0.35 }, "quick")
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = if is then ground:Lerp(Core.color("light"), 0.16) else ground }, "soft")
		end,
	}
end

-- A sign in the dark and one word.
function Note.round(base: GuiButton, color: Color3, size: number): any
	if size < 48 then
		return Note.button(base, color, size)
	end
	local ground = make("Frame", { Name = "Plate", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "dark", BackgroundTransparency = 0.12, Parent = base }, { Core.corner(shape().small), Core.stroke("line", 1.5, "Inner") })
	local light = make("Frame", { Name = "Lamp", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(0.5, 0), Size = UDim2.new(1, -16, 0, 3), BackgroundColor3 = "main", BackgroundTransparency = 1, Parent = ground })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	return {
		content = content, text = Core.color("light"), whole = true, ground = Core.color("dark"),
		paint = function() end,
		down = function(is: boolean)
			Core.move(content, { Position = UDim2.fromOffset(0, if is then 2 else 0) }, "quick")
		end,
		over = function(is: boolean)
			Core.move(light, { BackgroundTransparency = if is then 0 else 1 }, "soft")
		end,
	}
end

-- The board across the head: a little lighter, with the joint below it. No other joint, it would run through the words.
local function board(): Frame
	return make("Frame", { Name = "Board", Position = UDim2.fromOffset(2, 2), Size = UDim2.new(1, -4, 0, Core.HEAD - 3), BackgroundColor3 = "card" }, {
		make("Frame", { Name = "Joint", Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 2), BackgroundColor3 = "dark" }),
	})
end

-- Two nails hold the lower board.
local function nail(x: number): Frame
	return make("Frame", { Name = "Nail", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(x, if x == 0 then 7 else -7, 1, -7), Size = UDim2.fromOffset(4, 4), BackgroundColor3 = "line" }, { Core.corner(0.5) })
end

function Note.window(frame: Frame, title: string, _icon: string?): any
	local s = shape()
	make("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", ZIndex = 2, Parent = frame }, {
		Core.corner(s.corner), Core.stroke("line", s.stroke, "Inner"),
		make("UIShadow", { Color = "#000000", Offset = UDim2.fromOffset(0, 5), Transparency = 0.5 }),
		board(), nail(0), nail(1),
		-- the lamp that hangs over the middle
		make("Frame", { Name = "Lamp", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "gold" }, {
			make("UIGradient", { Type = Enum.GradientType.Elliptical, Offset = Vector2.new(0, -0.62), Scale = 1.5, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.76), NumberSequenceKeypoint.new(0.45, 0.93), NumberSequenceKeypoint.new(1, 1) }) }),
		}),
	})
	local strip = make("Frame", { Name = "TitleBar", Position = UDim2.fromOffset(14, -4), Size = UDim2.fromOffset(180, 45), Rotation = -1.4, ZIndex = 5, Parent = frame })
	paper(strip)
	tape(strip, UDim2.new(0, 6, 0, 3), -38)
	Core.heading(strip, title, { x = 24, y = 1, room = frame.Size.X.Offset - 260, color = "ink", hug = true })
	return { head = { text = Core.color("text"), ground = Core.color("paper") } }
end

-- A seam between two boards.
function Note.part(line: Frame)
	line.BackgroundColor3 = Core.color("line")
end

-- The chosen thing lies on paper under the lamp, the others stand in the half dark.
function Note.place(under: GuiObject, o: any): any
	if o.chosen then
		local sheet = make("Frame", { Name = "Chosen", Size = UDim2.new(1, 0, 1, -2), BackgroundColor3 = "note", Parent = under })
		paper(sheet)
		tape(sheet, UDim2.new(0.5, 0, 0, 0), -3)
		return { text = Core.color("ink"), soft = Core.color("ink+22"), a = "ink", b = "bad-20", dark = true }
	end
	if o.bay then
		make("Frame", { Name = "Lamp", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 0), Size = UDim2.new(1, 0, 0, o.bay + 6), BackgroundColor3 = o.color or "gold", Parent = under }, { lamp(if o.locked then 0.1 else 0.38) })
	end
	return { text = Core.color("text"), soft = Core.color("soft") }
end

function Note.card(frame: GuiObject, color: Color3?, bay: number?)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("line", 1.5, "Inner").Parent = frame
	if color then
		make("Frame", { Name = "Lamp", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 2), Size = UDim2.new(1, -4, 0, bay or 58), BackgroundColor3 = color, ZIndex = 0, Parent = frame }, { lamp(0.4) })
	end
end

-- A dark strip. It is there for the letters, not to be seen.
function Note.plate(frame: GuiObject): any
	frame.BackgroundColor3 = Core.color("dark")
	frame.BackgroundTransparency = 0.12
	Core.corner(shape().small).Parent = frame
	Core.stroke("line", 1.5, "Inner").Parent = frame
	return { text = Core.color("light"), ground = Core.color("dark") }
end

function Note.track(frame: GuiObject, color: Color3): any
	local onPaper = Core.light(color) < 0.12 -- ink on paper: a dark groove would make every bar look full
	frame.BackgroundColor3 = Core.color(if onPaper then "note-22" else "dark")
	if not onPaper then
		Core.stroke("line", 1.5).Parent = frame
	end
	return { fill = make("Frame", { Name = "Fill", BackgroundColor3 = color, Parent = frame }), text = Core.color("light"), outline = Core.color("ink") }
end

function Note.knob(frame: Frame)
	frame.BackgroundColor3 = Core.color("note")
	Core.stroke("ink", 2).Parent = frame
end

function Note.banner(frame: GuiObject, _color: Color3, large: boolean?): any
	paper(frame)
	frame.Rotation = if large then -1 else 0
	tape(frame, UDim2.new(1, -10, 0, 2), 34)
	return { text = Core.color("ink"), ground = Core.color("note") }
end

function Note.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("dark")
	Core.stroke("soft", 1.5, "Inner", 0.35).Parent = frame
end

function Note.tab(base: GuiButton, chosen: boolean): any
	base.BackgroundColor3, base.BackgroundTransparency = Core.color(if chosen then "note" else "card"), 0
	if not chosen then
		Core.stroke("line", 1.5, "Inner").Parent = base
	end
	return { text = Core.color(if chosen then "ink" else "text") }
end

function Note.best(frame: Frame): Color3
	frame.BackgroundColor3, frame.BackgroundTransparency = Core.color("note"), 0
	return Core.color("ink")
end

function Note.tag(frame: Frame): Color3
	frame.BackgroundColor3 = Core.color("new")
	return Core.color("ink")
end

function Note.face(frame: GuiObject)
	Core.stroke("note", 3.5).Parent = frame
end

function Note.panel(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("paper")
	Core.corner(shape().corner).Parent = frame
	Core.stroke("line", shape().stroke, "Inner").Parent = frame
	make("UIShadow", { Color = "#000000", Offset = UDim2.fromOffset(0, 5), Transparency = 0.5, Parent = frame })
end

function Note.name(frame: Frame): any
	paper(frame)
	frame.Rotation = -1.4
	tape(frame, UDim2.new(0, 4, 0, 2), -38)
	return { text = Core.color("ink") }
end

return Note

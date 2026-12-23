--!strict
-- @part skin-panel | look of the style "orbit": white hull plates with one big round corner, signal orange, small technical marks | needs interface-core
-- The functions and what they return are described in Skin.luau.

local Core = require("../Core")
local make = Core.make

local Panel = {}

local function shape(): any
	return Core.style.shape
end

-- Two opposite corners are round, the others nearly square: the shape of every plate of the station.
local function hull(large: number, small: number): UICorner
	return make("UICorner", { TopLeftRadius = UDim.new(0, small), TopRightRadius = UDim.new(0, large), BottomRightRadius = UDim.new(0, small), BottomLeftRadius = UDim.new(0, large) })
end

local function shadow(deep: number): any
	return make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, deep), Transparency = 0.7 })
end

-- Ticks along the upper edge, as on a ruler.
local function ruler(parent: Instance, props: any)
	local marks = make("Frame", props)
	marks.Name, marks.BackgroundColor3, marks.BackgroundTransparency, marks.Parent = "Ruler", Core.color("soft"), 0.35, parent
	Core.dashes(marks, 11, 0.13)
end

function Panel.button(base: GuiButton, color: Color3, height: number): any
	local small = height < 45 and base.Size.X.Offset <= height + 2
	local face = make("Frame", { Name = "Plate", Size = UDim2.new(1, 0, 1, -2), BackgroundColor3 = color, Parent = base }, { if small then Core.corner(shape().small) else hull(14, 5) })
	local line, under = Core.stroke(color:Lerp(Core.color("ink"), 0.45), 2, "Inner"), shadow(2)
	line.Parent, under.Parent = face, face
	local content = Core.box(nil, nil, { Name = "Content", Size = UDim2.new(1, 0, 1, -2), ZIndex = 3, Parent = base })
	local ground = color
	return {
		content = content, text = Core.on(color), offText = Core.color("text"),
		paint = function(now: Color3, off: boolean?)
			ground, face.BackgroundColor3, line.Color = now, now, if off then Core.color("edge") else now:Lerp(Core.color("ink"), 0.45)
			under.Enabled = not off
		end,
		down = function(is: boolean)
			under.Transparency = if is then 1 else 0.7
			Core.move(face, { BackgroundColor3 = if is then ground:Lerp(Core.color("ink"), 0.18) else ground, Position = UDim2.fromOffset(0, if is then 2 else 0) }, "quick")
			Core.move(content, { Position = UDim2.fromOffset(0, if is then 2 else 0) }, "quick")
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = if is then ground:Lerp(Core.color(if Core.light(ground) > 0.7 then "ink" else "light"), 0.08) else ground }, "quick")
		end,
	}
end

function Panel.round(base: GuiButton, color: Color3, size: number): any
	if size < 48 then
		return Panel.button(base, color, size)
	end
	local face = make("Frame", { Name = "Plate", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "card", Parent = base }, { hull(18, 6), Core.stroke("ink", 2, "Inner", 0.45), shadow(3) })
	local light = make("Frame", { Name = "Light", Position = UDim2.new(0, 14, 0, 0), Size = UDim2.new(1, -40, 0, 3), BackgroundColor3 = "main", BackgroundTransparency = 1, ZIndex = 2, Parent = face })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	return {
		content = content, text = Core.color("text"), whole = true, ground = Core.color("card"),
		paint = function() end,
		down = function(is: boolean)
			Core.move(face, { BackgroundColor3 = Core.color(if is then "line" else "card") }, "quick")
		end,
		over = function(is: boolean)
			Core.move(light, { BackgroundTransparency = if is then 0 else 1 }, "quick")
		end,
	}
end

function Panel.window(frame: Frame, title: string, _icon: string?): any
	make("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", ZIndex = 2, Parent = frame }, { hull(28, 6), Core.stroke("ink", 2, "Outer", 0.35), shadow(5) })
	-- the head is a plate of its own: white, a ruler along its upper edge, the orange flap of the station at its left
	local head = make("Frame", { Name = "TitleBar", Size = UDim2.new(1, 0, 0, Core.HEAD), BackgroundColor3 = "card", ZIndex = 4, Parent = frame }, {
		make("UICorner", { TopLeftRadius = UDim.new(0, 6), TopRightRadius = UDim.new(0, 28), BottomRightRadius = UDim.new(), BottomLeftRadius = UDim.new() }),
		make("Frame", { Name = "Seam", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 2), BackgroundColor3 = "edge" }),
		make("Frame", { Name = "Flap", Position = UDim2.fromOffset(-5, 10), Size = UDim2.fromOffset(12, 33), BackgroundColor3 = "main" }, { Core.corner(2) }),
	})
	ruler(head, { Position = UDim2.fromOffset(19, 4), Size = UDim2.new(1, -60, 0, 5) })
	Core.heading(head, title, { x = 19, y = 3, room = frame.Size.X.Offset - 230, color = "text" })
	return { head = { text = Core.color("text"), ground = Core.color("card") } }
end

function Panel.part(line: Frame)
	line.BackgroundColor3 = Core.color("edge")
end

-- A bay with corner marks, as if a camera looked at the thing.
local function bay(parent: Instance, high: number, color: any, marks: any)
	local ground = make("Frame", { Name = "Bay", Position = UDim2.fromOffset(6, 6), Size = UDim2.new(1, -12, 0, high), BackgroundColor3 = color, Parent = parent }, { Core.corner(3) })
	for i = 0, 3 do
		local right, low = i % 2, i // 2
		for _, flat in { true, false } do
			make("Frame", {
				Name = "Mark", AnchorPoint = Vector2.new(right, low), Position = UDim2.new(right, if right == 1 then -5 else 5, low, if low == 1 then -5 else 5),
				Size = if flat then UDim2.fromOffset(9, 1.5) else UDim2.fromOffset(1.5, 9), BackgroundColor3 = marks, Parent = ground,
			})
		end
	end
	return ground
end

-- The chosen plate is pulled out of the wall: white, with the orange flap.
function Panel.place(under: GuiObject, o: any): any
	if o.chosen then
		make("Frame", { Name = "Chosen", Size = UDim2.new(1, 0, 1, -3), BackgroundColor3 = "card", Parent = under }, {
			hull(18, 6), Core.stroke("ink", 2, "Inner"), shadow(3),
			make("Frame", { Name = "Flap", Position = UDim2.new(0.5, 0, 0, 0), AnchorPoint = Vector2.new(0.5, 0), Size = UDim2.new(0.42, 0, 0, 4), BackgroundColor3 = "main" }),
		})
	end
	if o.bay then
		local ground = bay(under, o.bay - 6, if o.locked then "off" else "bay", if o.chosen then "main" else "edge")
		if o.color and not o.locked then
			make("Frame", { Name = "Rarity", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 4), BackgroundColor3 = o.color, Parent = ground })
		end
	end
	return { text = Core.color("text"), soft = Core.color("soft") }
end

function Panel.card(frame: GuiObject, color: Color3?, height: number?)
	frame.BackgroundColor3 = Core.color("card")
	hull(16, 5).Parent = frame
	Core.stroke("edge", 2, "Inner").Parent = frame
	if color then
		make("Frame", { Name = "Rarity", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 4), BackgroundColor3 = color, Parent = bay(frame, (height or 58) - 5, "bay", "edge") })
	end
end

function Panel.plate(frame: GuiObject): any
	frame.BackgroundTransparency = 0
	frame.BackgroundColor3 = Core.color("card")
	hull(14, 5).Parent = frame
	Core.stroke("ink", 2, "Inner", 0.45).Parent = frame
	shadow(3).Parent = frame
	return { text = Core.color("text"), ground = Core.color("card") }
end

-- Twelve cells, each on or off.
function Panel.track(frame: GuiObject, color: Color3, plain: boolean?): any
	if plain then -- a switch: no cells, a sign lies on it
		frame.BackgroundColor3 = Core.color("line")
		Core.corner(4).Parent = frame
		return { fill = make("Frame", { Name = "Fill", BackgroundColor3 = color, Parent = frame }, { Core.corner(4) }), text = Core.color("text") }
	end
	frame.BackgroundTransparency = 1
	local cells = {}
	for i = 1, 12 do
		cells[i] = make("Frame", { Name = "Cell", Position = UDim2.new((i - 1) / 12, 1, 0, 0), Size = UDim2.new(1 / 12, -2, 1, 0), BackgroundColor3 = "line", Parent = frame }, { Core.corner(2) })
	end
	local fill = make("Frame", { Name = "Fill", BackgroundTransparency = 1, Parent = frame })
	return {
		fill = fill, text = Core.color("text"), outline = Core.color("card"),
		show = function(share: number)
			local on = math.ceil(share * 12 - 0.01)
			for i, cell in cells do
				cell.BackgroundColor3 = if i <= on then color else Core.color("line")
			end
		end,
	}
end

function Panel.knob(frame: Frame)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(4).Parent = frame
	Core.stroke("ink", 2).Parent = frame
end

function Panel.banner(frame: GuiObject, _color: Color3, large: boolean?): any
	frame.BackgroundColor3 = Core.color("card")
	hull(16, 5).Parent = frame
	Core.stroke("ink", 2, "Inner", 0.45).Parent = frame
	shadow(4).Parent = frame
	if large then
		make("Frame", { Name = "Flap", AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, -5, 0.5, 0), Size = UDim2.new(0, 12, 0.6, 0), BackgroundColor3 = "main", ZIndex = 3, Parent = frame }, { Core.corner(2) })
	end
	return { text = Core.color("text"), ground = Core.color("card") }
end

function Panel.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("ink", 2, "Inner", 0.45).Parent = frame
end

function Panel.tab(base: GuiButton, chosen: boolean): any
	base.BackgroundColor3, base.BackgroundTransparency = Core.color(if chosen then "card" else "off"), 0
	Core.corner(shape().small).Parent = base
	Core.stroke(if chosen then "ink" else "edge", 2, "Inner").Parent = base
	return { text = if chosen then Core.color("text") else Core.legible("soft", "off") }
end

function Panel.best(frame: Frame): Color3
	frame.BackgroundColor3, frame.BackgroundTransparency = Core.color("second"), 0
	Core.corner(4).Parent = frame
	return Core.color("light")
end

function Panel.tag(frame: Frame): Color3
	frame.BackgroundColor3 = Core.color("new")
	Core.corner(3).Parent = frame
	return Core.color("ink")
end

function Panel.face(frame: GuiObject)
	hull(20, 5).Parent = frame
	Core.stroke("ink", 2, "Inner").Parent = frame
end

function Panel.panel(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("paper")
	hull(28, 6).Parent = frame
	Core.stroke("ink", 2, "Outer", 0.35).Parent = frame
	shadow(5).Parent = frame
	ruler(frame, { Position = UDim2.fromOffset(190, 5), Size = UDim2.new(1, -240, 0, 5) })
end

function Panel.name(frame: Frame): any
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(4).Parent = frame
	Core.stroke("ink", 2, "Inner", 0.45).Parent = frame
	make("Frame", { Name = "Flap", Position = UDim2.new(0, -4, 0.2, 0), Size = UDim2.new(0, 8, 0.6, 0), BackgroundColor3 = "main", Parent = frame }, { Core.corner(2) })
	return { text = Core.color("text") }
end

return Panel

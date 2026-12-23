--!strict
-- @part skin-panel | look of the style "orbit": white hull plates with one big round corner, signal orange, small technical marks | needs interface-core
-- The functions and what they return are described in Skin.luau.

local Core = require("../Core")
local Icons = require("../../Icons")
local make = Core.make

local Panel = {}

local function shape(): any
	return Core.style.shape
end

-- Two opposite corners are round, the others nearly square: the shape of every plate of the station.
local function hull(large: number, small: number): UICorner
	return make("UICorner", { TopLeftRadius = UDim.new(0, small), TopRightRadius = UDim.new(0, large), BottomRightRadius = UDim.new(0, small), BottomLeftRadius = UDim.new(0, large) })
end

local function screw(parent: Instance, at: UDim2)
	make("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = at, Size = UDim2.fromOffset(9, 9), BackgroundColor3 = "line", ZIndex = 3, Parent = parent }, {
		Core.corner(0.5), make("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(6, 1.5), Rotation = 38, BackgroundColor3 = "soft" }),
	})
end

-- The picture lies in a darker cell at the left, as on a switch board.
function Panel.button(base: GuiButton, color: Color3, height: number): any
	local small = height < 45 and base.Size.X.Offset <= height + 2
	local face = make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = color, Parent = base }, { Core.corner(shape().small) })
	local line = Core.stroke(color:Lerp(Core.color("ink"), 0.28), 1.5, "Inner")
	line.Parent = face
	local lip = make("Frame", { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -4), Size = UDim2.new(0, if small then 14 else 26, 0, 3), BackgroundColor3 = color:Lerp(Core.color("ink"), 0.35), Parent = face }, { Core.corner(0.5) })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	local ground = color
	return {
		content = content, text = Core.on(color),
		paint = function(now: Color3, off: boolean?)
			ground, face.BackgroundColor3, line.Color = now, now, now:Lerp(Core.color("ink"), if off then 0.1 else 0.28)
			lip.Visible = not off
			lip.BackgroundColor3 = now:Lerp(Core.color("ink"), 0.35)
		end,
		down = function(is: boolean)
			Core.move(face, { BackgroundColor3 = if is then ground:Lerp(Core.color("ink"), 0.18) else ground }, "quick")
			Core.move(lip, { Size = UDim2.new(if is then 0.6 else 0, if is then 0 else (if small then 14 else 26), 0, 3) }, "quick")
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = if is then ground:Lerp(Color3.new(1, 1, 1), 0.22) else ground }, "quick")
		end,
	}
end

function Panel.round(base: GuiButton, color: Color3, size: number): any
	if size < 48 then
		return Panel.button(base, color, size)
	end
	local face = make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = "card", BackgroundTransparency = 0.04, Parent = base }, { hull(20, 6), Core.stroke("ink", 1.5, "Inner", 0.72) })
	local light = make("Frame", { Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(7, 7), BackgroundColor3 = color, ZIndex = 2, Parent = face }, { Core.corner(0.5) })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	return {
		content = content, text = Core.color("second"), label = Core.color("text"), labelDown = -3, ground = Core.color("card"),
		paint = function(now: Color3)
			light.BackgroundColor3 = now
		end,
		down = function(is: boolean)
			Core.move(face, { BackgroundColor3 = Core.color(if is then "line" else "card") }, "quick")
		end,
		over = function(is: boolean)
			Core.move(light, { Size = if is then UDim2.new(1, -20, 0, 7) else UDim2.fromOffset(7, 7) }, "quick")
		end,
	}
end

function Panel.window(frame: Frame, title: string, icon: string?): any
	make("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "paper", ZIndex = 2, Parent = frame }, {
		hull(30, 6), Core.stroke("#FFFFFF", 3, "Inner"), Core.stroke("ink", 1.5, "Outer", 0.55),
		make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, 6), BlurRadius = UDim.new(0, 18), Transparency = 0.55 }),
	})
	-- a measuring line along the upper edge
	local marks = make("Frame", { Position = UDim2.new(0, 12, 0, 5), Size = UDim2.new(1, -56, 0, 6), BackgroundColor3 = "soft", ZIndex = 3, Parent = frame })
	local tick = make("UIGradient", { TileMode = Enum.GradientTileMode.Repeat, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.45), NumberSequenceKeypoint.new(0.11, 0.45), NumberSequenceKeypoint.new(0.13, 1), NumberSequenceKeypoint.new(1, 1) }), Parent = marks })
	local function see()
		if marks.AbsoluteSize.X > 0 then
			tick.Scale = 11 * Core.device.scale / marks.AbsoluteSize.X
		end
	end
	marks:GetPropertyChangedSignal("AbsoluteSize"):Connect(see)
	see()
	local head = make("Frame", { Name = "TitleBar", Position = UDim2.fromOffset(0, 14), Size = UDim2.new(1, 0, 0, 34), BackgroundTransparency = 1, ZIndex = 4, Parent = frame }, {
		make("Frame", { Position = UDim2.fromOffset(-5, 2), Size = UDim2.fromOffset(12, 28), BackgroundColor3 = "main" }, { Core.corner(2) }),
		make("Frame", { Position = UDim2.new(0, 18, 1, 0), Size = UDim2.new(1, -36, 0, 1.5), BackgroundColor3 = "line" }),
	})
	make("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(18, 0), Size = UDim2.new(1, -80, 1, 0), Parent = head }, {
		Core.list("across", 10), if icon then Icons.draw(icon, 26, Core.color("second"), Core.color("main")) else nil,
		make("TextLabel", { Name = "Title", Text = title:upper(), FontFace = Core.font("title"), TextSize = Core.textSize("title", "title"), TextColor3 = "text", Size = UDim2.new(0, 0, 1, 0), AutomaticSize = Enum.AutomaticSize.X }),
	})
	screw(frame, UDim2.new(1, -14, 1, -14))
	screw(frame, UDim2.new(0, 14, 1, -14))
	return {
		body = Core.box(nil, nil, { Name = "Content", Position = UDim2.fromOffset(16, 54), Size = UDim2.new(1, -32, 1, -70), Parent = frame }),
		close = { at = UDim2.new(1, -8, 0, 6), anchor = Vector2.new(1, 0), kind = "plain" },
	}
end

-- A bay with corner marks, as if a camera looked at the thing. Rarity is the lamp and the line below it.
function Panel.card(frame: GuiObject, color: Color3?, height: number?)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("line", 1.5, "Inner").Parent = frame
	if color then
		local bay = make("Frame", { Position = UDim2.fromOffset(5, 5), Size = UDim2.new(1, -10, 0, (height or 58) - 5), BackgroundColor3 = "bay", ZIndex = 0, Parent = frame }, { Core.corner(3) })
		for i = 0, 3 do
			local right, low = i % 2, i // 2
			for _, flat in { true, false } do
				make("Frame", {
					AnchorPoint = Vector2.new(right, low), Position = UDim2.new(right, if right == 1 then -5 else 5, low, if low == 1 then -5 else 5),
					Size = if flat then UDim2.fromOffset(9, 1.5) else UDim2.fromOffset(1.5, 9), BackgroundColor3 = "soft", BackgroundTransparency = 0.35, Parent = bay,
				})
			end
		end
		make("Frame", { Name = "Rarity", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 4), BackgroundColor3 = color, Parent = bay }, { Core.corner(2) })
	end
end

function Panel.plate(frame: GuiObject): any
	frame.BackgroundColor3 = Core.color("card")
	frame.BackgroundTransparency = 0.05
	hull(16, 5).Parent = frame
	Core.stroke("ink", 1.5, "Inner", 0.75).Parent = frame
	return { text = Core.color("text"), ground = Core.color("card") }
end

-- Twelve cells, each on or off.
function Panel.track(frame: GuiObject, color: Color3): any
	frame.BackgroundTransparency = 1
	local cells = {}
	for i = 1, 12 do
		cells[i] = make("Frame", { Position = UDim2.new((i - 1) / 12, 1, 0, 0), Size = UDim2.new(1 / 12, -2, 1, 0), BackgroundColor3 = "line", Parent = frame }, { Core.corner(2) })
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

function Panel.banner(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("card")
	hull(16, 5).Parent = frame
	Core.stroke("ink", 1.5, "Inner", 0.7).Parent = frame
	make("UIShadow", { Color = "ink", Offset = UDim2.fromOffset(0, 4), BlurRadius = UDim.new(0, 10), Transparency = 0.6, Parent = frame })
	make("Frame", { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, -4, 0.5, 0), Size = UDim2.new(0, 8, 0.6, 0), BackgroundColor3 = color, ZIndex = 3, Parent = frame }, { Core.corner(2) })
	return { text = Core.color("text"), ground = Core.color("card"), sign = color:Lerp(Core.color("ink"), 0.15) }
end

function Panel.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("bay")
	Core.corner(shape().small).Parent = frame
	Core.stroke("line", 1.5, "Inner").Parent = frame
end

function Panel.tab(base: GuiButton, chosen: boolean): any
	base.BackgroundColor3, base.BackgroundTransparency = Core.color(if chosen then "card" else "paper"), if chosen then 0 else 1
	Core.corner(shape().small).Parent = base
	if chosen then
		Core.stroke("line", 1.5, "Inner").Parent = base
		make("Frame", { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -3), Size = UDim2.new(0.5, 0, 0, 3), BackgroundColor3 = "main", Parent = base }, { Core.corner(0.5) })
	end
	return { text = Core.color(if chosen then "text" else "soft") }
end

return Panel

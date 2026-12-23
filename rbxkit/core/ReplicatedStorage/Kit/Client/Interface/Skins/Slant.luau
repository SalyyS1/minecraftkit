--!strict
-- @part skin-slant | look of the style "neon": asphalt, cut corners, one acid colour in flat blocks, warning stripes | needs interface-core
-- The functions and what they return are described in Skin.luau. No glow and no fade: colour is a block or it is not there.

local Core = require("../Core")
local Icons = require("../../Icons")
local make = Core.make

local Slant = {}

-- A flat block with two corners taken off.
local function block(parent: Instance, color: any, leg: number, props: any?): Frame
	local frame = make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = color, Parent = parent })
	for key, value in props or {} do
		(frame :: any)[key] = value
	end
	Core.cut(frame, leg, true)
	return frame
end

function Slant.button(base: GuiButton, color: Color3, height: number): any
	local leg = math.min(13, height * 0.28)
	local back = block(base, color:Lerp(Core.color("ink"), 0.62), leg, { Position = UDim2.fromOffset(4, 4) })
	local face = block(base, color, leg)
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	local ground = color
	return {
		content = content, text = Core.on(color),
		paint = function(now: Color3, off: boolean?)
			ground, face.BackgroundColor3 = now, now
			back.Visible = not off
		end,
		down = function(is: boolean)
			for _, part in { face, content } do
				Core.move(part, { Position = if is then UDim2.fromOffset(3, 3) else UDim2.new() }, "quick")
			end
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = if is then Core.color("light") else ground }, "quick")
		end,
	}
end

function Slant.round(base: GuiButton, color: Color3, size: number): any
	if size < 48 then
		return Slant.button(base, color, size)
	end
	local face = block(base, "dark", 12, { BackgroundTransparency = 0.08 })
	local bar = make("Frame", { Position = UDim2.fromScale(0, 0), Size = UDim2.new(0, 4, 1, -12), BackgroundColor3 = color, ZIndex = 2, Parent = base })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	return {
		content = content, text = color, label = Core.color("light"), labelDown = -2, ground = Core.color("dark"),
		paint = function(now: Color3)
			bar.BackgroundColor3 = now
		end,
		down = function(is: boolean)
			Core.move(content, { Position = UDim2.fromOffset(if is then 3 else 0, 0) }, "quick")
			Core.move(bar, { Size = UDim2.new(if is then 1 else 0, if is then 0 else 4, 1, -12) }, "quick")
		end,
		over = function(is: boolean)
			Core.move(bar, { Size = UDim2.new(0, if is then 9 else 4, 1, -12) }, "quick")
			Core.move(face, { BackgroundColor3 = Core.color(if is then "plain" else "dark") }, "quick")
		end,
	}
end

function Slant.window(frame: Frame, title: string, icon: string?): any
	local s = Core.style.shape
	block(frame, "main", 26, { Position = UDim2.fromOffset(-7, 7), ZIndex = 1 })
	block(frame, "paper", 26, { Name = "Background", ZIndex = 2 })
	-- the title is a block of colour that sticks out to the left, with stripes running out of it
	local head = make("Frame", { Name = "TitleBar", Position = UDim2.fromOffset(-18, -14), Size = UDim2.fromOffset(200, 48), BackgroundTransparency = 1, ZIndex = 5, Parent = frame })
	block(head, "main", 14, { ZIndex = 1 })
	local tail = make("Frame", { Position = UDim2.new(1, 6, 0, 30), Size = UDim2.fromOffset(96, 12), BackgroundTransparency = 1, ClipsDescendants = true, Parent = head })
	Core.stripes(tail, "main", 0, 14, -45)
	local row = make("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(0, 48), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 3, Parent = head }, {
		Core.list("across", 9), Core.pad(0, 26, 0, 16), if icon then Icons.draw(icon, 28, Core.color("ink"), Core.color("ink"):Lerp(Core.color("main"), 0.45)) else nil,
		make("TextLabel", { Name = "Title", Text = title:upper(), FontFace = Core.font("title", true), TextSize = Core.textSize("title", "title"), TextColor3 = "ink", Size = UDim2.fromOffset(0, 46), AutomaticSize = Enum.AutomaticSize.X }),
	})
	Core.hug(head, row)
	return {
		body = Core.box(nil, nil, { Name = "Content", Position = UDim2.fromOffset(18, 44), Size = UDim2.new(1, -36, 1, -60), Parent = frame }),
		close = { at = UDim2.new(1, -4, 0, -20), anchor = Vector2.new(1, 0), kind = "second" },
		pad = s.pad,
	}
end

function Slant.card(frame: GuiObject, color: Color3?, height: number?)
	local high = height or 58
	frame.BackgroundTransparency = 1
	block(frame, "card", 12, { ZIndex = 0 })
	if color then
		local bay = make("Frame", { Size = UDim2.new(1, 0, 0, high), BackgroundTransparency = 1, ClipsDescendants = true, ZIndex = 0, Parent = frame })
		local ground = block(bay, color:Lerp(Core.color("ink"), 0.7), 12)
		ground.Size = UDim2.new(1, 0, 1, 14)
		Core.stripes(bay, color, 0.86, 26, -45)
		make("Frame", { Position = UDim2.new(0, 0, 0, high - 2), Size = UDim2.new(1, 0, 0, 3), BackgroundColor3 = color, ZIndex = 1, Parent = frame })
	end
end

function Slant.plate(frame: GuiObject): any
	frame.BackgroundTransparency = 1
	block(frame, "dark", 9, { BackgroundTransparency = 0.1, ZIndex = 0 })
	make("Frame", { Size = UDim2.new(0, 4, 1, -9), BackgroundColor3 = "main", Parent = frame })
	return { text = Core.color("light"), ground = Core.color("dark") }
end

function Slant.track(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("ink")
	Core.stroke("line", 2).Parent = frame
	local fill = make("Frame", { Name = "Fill", BackgroundColor3 = color, ClipsDescendants = true, Parent = frame })
	Core.stripes(fill, "ink", 0.84, 16, -45)
	make("Frame", { Name = "TitleBar", AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), Size = UDim2.new(0, 4, 1, 0), BackgroundColor3 = "light", ZIndex = 2, Parent = fill })
	return { fill = fill, text = Core.color("light"), outline = Core.color("ink") }
end

function Slant.banner(frame: GuiObject, color: Color3): any
	frame.BackgroundTransparency = 1
	block(frame, color:Lerp(Core.color("ink"), 0.62), 12, { Position = UDim2.fromOffset(5, 5), ZIndex = 0 })
	block(frame, color, 12, { ZIndex = 1 })
	return { text = Core.on(color) }
end

function Slant.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("ink")
	Core.stroke("line", 2, "Inner").Parent = frame
end

function Slant.tab(base: GuiButton, chosen: boolean): any
	base.BackgroundTransparency = 1
	block(base, if chosen then "main" else "card", 10, { ZIndex = 0 })
	base.BackgroundColor3 = Core.color(if chosen then "main" else "card")
	return { text = Core.color(if chosen then "ink" else "text") }
end

return Slant

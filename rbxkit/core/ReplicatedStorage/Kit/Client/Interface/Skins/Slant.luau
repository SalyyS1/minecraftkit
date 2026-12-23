--!strict
-- @part skin-slant | look of the style "neon": asphalt and road paint, cut corners, one yellow in flat blocks, warning stripes | needs interface-core
-- The functions and what they return are described in Skin.luau. No glow and no fade: colour is a block or it is not there.

local Core = require("../Core")
local make = Core.make

local Slant = {}

-- A flat block with two corners taken off.
local function block(parent: Instance, color: any, leg: number, props: any?): Frame
	local frame = make("Frame", { Name = "Block", Size = UDim2.fromScale(1, 1), BackgroundColor3 = color, Parent = parent })
	for key, value in props or {} do
		(frame :: any)[key] = value
	end
	Core.cut(frame, leg, true)
	return frame
end

function Slant.button(base: GuiButton, color: Color3, height: number): any
	local leg = math.min(13, height * 0.26)
	local back = block(base, Core.color("ink"), leg, { Name = "Shade", Position = UDim2.fromOffset(4, 4), Size = UDim2.new(1, -4, 1, -4) })
	local edge = block(base, Core.color("edge"), leg, { Name = "Edge", Size = UDim2.new(1, -4, 1, -4), Visible = false })
	local face = block(base, color, leg, { Name = "Plate", Size = UDim2.new(1, -4, 1, -4) })
	local content = Core.box(nil, nil, { Name = "Content", Size = UDim2.new(1, -4, 1, -4), ZIndex = 3, Parent = base })
	local ground = color
	return {
		content = content, text = Core.on(color), offText = Core.color("text"),
		paint = function(now: Color3, off: boolean?)
			ground, face.BackgroundColor3 = now, now
			back.Visible, edge.Visible = not off, off == true
			face.Position, face.Size = if off then UDim2.fromOffset(2, 2) else UDim2.new(), if off then UDim2.new(1, -8, 1, -8) else UDim2.new(1, -4, 1, -4)
		end,
		down = function(is: boolean)
			for _, part in { face, content } do
				Core.move(part, { Position = if is then UDim2.fromOffset(4, 4) else UDim2.new() }, "quick")
			end
		end,
		over = function(is: boolean)
			Core.move(face, { BackgroundColor3 = if is then ground:Lerp(Core.color("light"), 0.3) else ground }, "quick")
		end,
	}
end

function Slant.round(base: GuiButton, color: Color3, size: number): any
	if size < 48 then
		return Slant.button(base, color, size)
	end
	local face = block(base, "dark", 12, { Name = "Plate", BackgroundTransparency = 0.05 })
	local bar = make("Frame", { Name = "Paint", Size = UDim2.new(0, 4, 1, -12), BackgroundColor3 = "main", ZIndex = 2, Parent = base })
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 3, Parent = base })
	return {
		content = content, text = Core.color("light"), whole = true, ground = Core.color("dark"),
		paint = function() end,
		down = function(is: boolean)
			Core.move(content, { Position = UDim2.fromOffset(if is then 3 else 0, 0) }, "quick")
		end,
		over = function(is: boolean)
			Core.move(bar, { Size = UDim2.new(0, if is then 9 else 4, 1, -12) }, "quick")
			Core.move(face, { BackgroundColor3 = Core.color(if is then "plain" else "dark") }, "quick")
		end,
	}
end

function Slant.window(frame: Frame, title: string, _icon: string?): any
	block(frame, "main", 26, { Name = "Paint", Position = UDim2.fromOffset(-7, 7), ZIndex = 1 })
	block(frame, "paper", 26, { Name = "Background", ZIndex = 2 })
	-- the title is a block of paint that sticks out to the left, a strip of warning stripes runs out of it
	local head = make("Frame", { Name = "TitleBar", Position = UDim2.fromOffset(-14, -4), Size = UDim2.fromOffset(200, 48), BackgroundTransparency = 1, ZIndex = 5, Parent = frame })
	block(head, "main", 14, { Name = "Block", ZIndex = 1 })
	local tail = make("Frame", { Name = "Stripes", Position = UDim2.new(1, 8, 0, 18), Size = UDim2.fromOffset(84, 12), BackgroundTransparency = 1, ClipsDescendants = true, Parent = head })
	Core.stripes(tail, "main", 0, 14, -45)
	Core.heading(head, title, { x = 27, y = -1, room = frame.Size.X.Offset - 250, color = "ink", hug = function(width)
		tail.Visible = width < frame.Size.X.Offset - 330 -- the stripes make room for a long title and for what stands beside the cross
	end })
	return { head = { text = Core.color("text"), ground = Core.color("paper") } }
end

function Slant.part(line: Frame)
	line.BackgroundColor3 = Core.color("line")
	make("Frame", { Name = "Paint", Position = UDim2.fromOffset(0, 0), Size = UDim2.new(1, 0, 0, 34), BackgroundColor3 = "main", Parent = line })
end

-- The chosen thing is painted onto the road.
function Slant.place(under: GuiObject, o: any): any
	if o.chosen then
		block(under, "main", 14, { Name = "Chosen" })
		return { text = Core.color("ink"), soft = Core.color("ink"), a = "ink", b = "ink+38", dark = true }
	end
	block(under, "card", 14, { Name = "Tile" })
	if o.bay then
		if o.locked then
			local bay = make("Frame", { Name = "Closed", Size = UDim2.new(1, 0, 0, o.bay + 4), BackgroundTransparency = 1, ClipsDescendants = true, Parent = under })
			Core.stripes(bay, "ink", 0.6, 26, -45)
		elseif o.color then
			make("Frame", { Name = "Rarity", Position = UDim2.new(0, 0, 0, o.bay + 4), Size = UDim2.new(1, 0, 0, 3), BackgroundColor3 = o.color, Parent = under })
		end
	end
	return { text = Core.color("text"), soft = Core.color("soft") }
end

function Slant.card(frame: GuiObject, color: Color3?, height: number?)
	local high = height or 58
	frame.BackgroundTransparency = 1
	block(frame, "card", 12, { ZIndex = 0 })
	if color then
		make("Frame", { Name = "Rarity", Position = UDim2.new(0, 0, 0, high - 2), Size = UDim2.new(1, 0, 0, 3), BackgroundColor3 = color, ZIndex = 1, Parent = frame })
	end
end

function Slant.plate(frame: GuiObject): any
	frame.BackgroundTransparency = 1
	block(frame, "dark", 9, { BackgroundTransparency = 0.05, ZIndex = 0 })
	make("Frame", { Name = "Paint", Size = UDim2.new(0, 4, 1, -9), BackgroundColor3 = "main", Parent = frame })
	return { text = Core.color("light"), ground = Core.color("dark") }
end

function Slant.track(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("line")
	return { fill = make("Frame", { Name = "Fill", BackgroundColor3 = color, Parent = frame }), text = Core.color("light"), outline = Core.color("ink") }
end

function Slant.knob(frame: Frame)
	frame.BackgroundColor3 = Core.color("light")
	Core.stroke("ink", 2).Parent = frame
end

function Slant.banner(frame: GuiObject, _color: Color3, large: boolean?): any
	frame.BackgroundTransparency = 1
	block(frame, "ink", 12, { Name = "Shade", Position = UDim2.fromOffset(5, 5), ZIndex = 0 })
	block(frame, if large then "main" else "card", 12, { ZIndex = 1 })
	return if large then { text = Core.color("ink"), ground = Core.color("main") } else { text = Core.color("text"), ground = Core.color("card") }
end

function Slant.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("ink")
	Core.stroke("edge", 2, "Inner").Parent = frame
end

function Slant.tab(base: GuiButton, chosen: boolean): any
	base.BackgroundTransparency = 1
	block(base, if chosen then "main" else "card", 10, { ZIndex = 0 })
	base.BackgroundColor3 = Core.color(if chosen then "main" else "card")
	return { text = Core.color(if chosen then "ink" else "text") }
end

function Slant.best(frame: Frame): Color3
	frame.BackgroundColor3, frame.BackgroundTransparency = Core.color("light"), 0
	return Core.color("ink")
end

function Slant.tag(frame: Frame): Color3
	frame.BackgroundColor3 = Core.color("light")
	return Core.color("ink")
end

function Slant.face(frame: GuiObject)
	Core.stroke("main", 3).Parent = frame
end

function Slant.panel(frame: GuiObject)
	frame.BackgroundTransparency = 1
	block(frame, "main", 22, { Name = "Paint", Position = UDim2.fromOffset(-7, 7), ZIndex = 0 })
	block(frame, "paper", 22, { Name = "Background", ZIndex = 1 })
end

function Slant.name(frame: Frame): any
	frame.BackgroundTransparency = 1
	block(frame, "main", 8, { ZIndex = 0 })
	return { text = Core.color("ink") }
end

return Slant

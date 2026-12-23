--!strict
-- @part skin-banner | look of the style "hearth": parchment in a timber frame, a cloth banner as title, shields as buttons | needs interface-core, icons
-- The functions and what they return are described in Skin.luau.

local Core = require("../Core")
local Icons = require("../../Icons")
local make = Core.make

local Banner = {}

-- the silhouette of the round buttons, a shield with a flat top
Icons.add("crest", "leaf 12 8.4 18.4 12.4 1.6 1.6 0 0 a | tri 2.8 14.4 21.2 14.4 12 23.2 a | leaf 16.6 8.4 9.2 12.4 0 1.6 0 0 b | tri 12 14.4 21.2 14.4 12 23.2 b")

local function shape(): any
	return Core.style.shape
end

local function diamond(parent: Instance, at: UDim2, size: number, color: any)
	make("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = at, Size = UDim2.fromOffset(size, size), Rotation = 45, BackgroundColor3 = color, ZIndex = 4, Parent = parent }, {
		Core.stroke("ink", 1.5),
	})
end

-- A plate with a thin line of brass inside its edge.
function Banner.button(base: GuiButton, color: Color3, height: number): any
	local edge = shape().edge
	local under = make("Frame", { Size = UDim2.fromScale(1, 1), Parent = base }, { Core.corner(shape().small), Core.stroke("ink", 2) })
	local fade = Core.fade("light", "light")
	local face = make("Frame", { Size = UDim2.new(1, 0, 1, -edge), BackgroundColor3 = "#FFFFFF", Parent = base }, { Core.corner(shape().small), fade })
	local brass = make("Frame", { Position = UDim2.fromOffset(4, 4), Size = UDim2.new(1, -8, 1, -8), BackgroundTransparency = 1, Parent = face }, { Core.stroke("gold", 1, "Inner", 0.25) })
	diamond(brass, UDim2.fromScale(0, 0.5), 5, "gold")
	diamond(brass, UDim2.fromScale(1, 0.5), 5, "gold")
	local content = Core.box(nil, nil, { Name = "Content", Size = UDim2.new(1, 0, 1, -edge), ZIndex = 5, Parent = base })
	local function paint(now: Color3, off: boolean?)
		under.BackgroundColor3 = now:Lerp(Core.color("ink"), 0.55)
		fade.Color = ColorSequence.new(now:Lerp(Core.color("light"), 0.1), now:Lerp(Core.color("ink"), 0.12))
		brass.Visible = not off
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
			Core.move(face, { BackgroundColor3 = Core.color(if is then "#FFFFFF" else "#E9E4DA") }, "quick")
		end,
	}
end

function Banner.round(base: GuiButton, color: Color3, size: number): any
	if size < 48 then
		return Banner.button(base, color, size)
	end
	local pop = make("UIScale", {})
	local holder = Core.box(nil, nil, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Parent = base }, { pop })
	local crest: Frame? = nil
	local function paint(now: Color3)
		if crest then
			crest:Destroy()
		end
		local new = Icons.draw("crest", size + 6, now, now:Lerp(Core.color("ink"), 0.22), Core.color("gold"), 1.1)
		local dark = Icons.draw("crest", size + 6, now, now, Core.color("ink"), 1.9)
		dark.Parent, dark.Position, dark.AnchorPoint = new, UDim2.fromScale(0.5, 0.5), Vector2.new(0.5, 0.5)
		dark.ZIndex = -1
		new.AnchorPoint, new.Position, new.Parent = Vector2.new(0.5, 0.5), UDim2.new(0.5, 0, 0.5, 2), holder
		crest = new
	end
	paint(color)
	local content = Core.box(nil, nil, { Name = "Content", ZIndex = 5, Parent = holder })
	return {
		content = content, text = Core.on(color), label = Core.color("light"), labelOutline = Core.color("ink"), labelDown = 1, ground = color, paint = paint,
		down = function(is: boolean)
			Core.move(pop, { Scale = if is then 0.92 else 1 }, "quick")
		end,
		over = function(is: boolean)
			Core.move(pop, { Scale = if is then 1.06 else 1 }, "quick")
		end,
	}
end

-- The tail of the banner: two halves, each cut from the notch to its corner.
local function tail(parent: Instance, side: number, color: Color3)
	for half = 0, 1 do
		local piece = make("Frame", {
			AnchorPoint = Vector2.new(if side < 0 then 1 else 0, 0), Position = UDim2.new(if side < 0 then 0 else 1, -side * 14, 0, 9 + half * 20), Size = UDim2.fromOffset(38, 20),
			BackgroundColor3 = color, ZIndex = 1, Parent = parent,
		})
		-- the end is cut from the outer corner to 12 units inside
		Core.slice(piece, 38, 20, side * 19, if half == 0 then -10 else 10, side * 20, if half == 0 then 12 else -12)
	end
end

function Banner.window(frame: Frame, title: string, icon: string?): any
	local s = shape()
	make("Frame", { Name = "Background", Size = UDim2.fromScale(1, 1), BackgroundColor3 = "#FFFFFF", ZIndex = 2, Parent = frame }, {
		Core.corner(s.corner), Core.stroke("wood", s.stroke),
		make("UIGradient", { Type = Enum.GradientType.Elliptical, Scale = 1.5, Color = ColorSequence.new(Core.color("paper"), Core.color("paper-14")) }),
		make("UIShadow", { Color = "ink", Spread = UDim2.fromOffset(s.stroke + 2, s.stroke + 2), Offset = UDim2.fromOffset(0, 5) }),
		make("Frame", { Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1 }, { Core.stroke("ink", 1.5, "Inner", 0.4) }),
		make("Frame", { Position = UDim2.fromOffset(-s.stroke, -s.stroke), Size = UDim2.new(1, s.stroke * 2, 1, s.stroke * 2), BackgroundTransparency = 1 }, { Core.corner(s.corner + 2), Core.stroke("wood+18", 1.5, "Inner", 0.3) }),
	})
	for _, at in { UDim2.fromScale(0, 0), UDim2.fromScale(1, 0), UDim2.fromScale(0, 1), UDim2.fromScale(1, 1) } do
		diamond(frame, at, 15, "gold")
	end
	local cloth = make("Frame", { Name = "TitleBar", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, -24), Size = UDim2.fromOffset(200, 50), BackgroundTransparency = 1, ZIndex = 5, Parent = frame })
	tail(cloth, -1, Core.color("main-38"))
	tail(cloth, 1, Core.color("main-38"))
	make("Frame", { Size = UDim2.new(1, 0, 0, 44), BackgroundColor3 = "#FFFFFF", ZIndex = 2, Parent = cloth }, {
		Core.fade("main+6", "main-14"), Core.stroke("ink", 2),
		make("Frame", { Position = UDim2.fromOffset(0, 4), Size = UDim2.new(1, 0, 1, -8), BackgroundTransparency = 1 }, {
			make("Frame", { Size = UDim2.new(1, 0, 0, 1.5), BackgroundColor3 = "gold" }), make("Frame", { Position = UDim2.new(0, 0, 1, -1), Size = UDim2.new(1, 0, 0, 1.5), BackgroundColor3 = "gold" }),
		}),
	})
	local row = make("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(0, 44), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 4, Parent = cloth }, {
		Core.list("across", 10), Core.pad(0, 30), if icon then Icons.draw(icon, 26, Core.color("light"), Core.color("gold")) else nil,
		make("TextLabel", {
			Name = "Title", Text = title, FontFace = Core.font("title", true), TextSize = Core.textSize("title", "title"), TextColor3 = "light", Size = UDim2.fromOffset(0, 40), AutomaticSize = Enum.AutomaticSize.X,
		}, { make("UIShadow", { Mode = Enum.ApplyShadowMode.Text, Color = "ink", Offset = UDim2.fromOffset(0, 2) }) }),
	})
	Core.hug(cloth, row)
	return {
		body = Core.box(nil, nil, { Name = "Content", Position = UDim2.fromOffset(14, 40), Size = UDim2.new(1, -28, 1, -54), Parent = frame }),
		close = { at = UDim2.new(1, 8, 0, -18), anchor = Vector2.new(1, 0), kind = "bad" },
	}
end

-- A niche with a round top, as in a stone wall, and a wax seal in the colour of the rarity.
function Banner.card(frame: GuiObject, color: Color3?, bay: number?)
	local high = (bay or 58) - 5
	local arch = UDim.new(0, math.floor(high * 0.47))
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("line", 2, "Inner").Parent = frame
	if color then
		make("Frame", { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 5), Size = UDim2.fromOffset(math.floor(high * 1.36), high), BackgroundColor3 = "#FFFFFF", ZIndex = 0, Parent = frame }, {
			make("UICorner", { TopLeftRadius = arch, TopRightRadius = arch, BottomLeftRadius = UDim.new(0, 2), BottomRightRadius = UDim.new(0, 2) }),
			Core.fade("wood-30", "wood+10"), Core.stroke("wood-45", 2, "Inner"),
		})
		make("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(1, -16, 0, 17), Size = UDim2.fromOffset(18, 18), BackgroundColor3 = color, ZIndex = 1, Parent = frame }, {
			Core.corner(0.5), Core.stroke(color:Lerp(Core.color("ink"), 0.45), 2.5, "Inner"),
		})
	end
end

function Banner.plate(frame: GuiObject): any
	frame.BackgroundColor3 = Core.color("dark")
	frame.BackgroundTransparency = 0.06
	Core.corner(shape().small).Parent = frame
	Core.stroke("gold", 1.5).Parent = frame
	make("UIStroke", { Color = "ink", Thickness = 2, BorderOffset = UDim.new(0, 1.5), ZIndex = 0, Parent = frame })
	return { text = Core.color("light"), ground = Core.color("dark") }
end

function Banner.track(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("ink")
	Core.corner(2).Parent = frame
	Core.stroke("wood", 2).Parent = frame
	local fill = make("Frame", { Name = "Fill", BackgroundColor3 = "#FFFFFF", Parent = frame }, { Core.corner(2), Core.fade(color:Lerp(Core.color("light"), 0.22), color:Lerp(Core.color("ink"), 0.12)) })
	for side = 0, 1 do
		make("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(side, 0.5), Size = UDim2.new(0, 6, 1, 8), BackgroundColor3 = "gold", ZIndex = 3, Parent = frame }, { Core.corner(1), Core.stroke("ink", 1.5) })
	end
	return { fill = fill, text = Core.color("light"), outline = Core.color("ink") }
end

-- A scroll: rolls at both ends, the colour of the message as a line above and below.
function Banner.banner(frame: GuiObject, color: Color3): any
	frame.BackgroundColor3 = Core.color("card")
	Core.stroke("ink", 2).Parent = frame
	for side = 0, 1 do
		make("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(side, 0.5), Size = UDim2.new(0, 12, 1, 10), BackgroundColor3 = "paper-14", ZIndex = 3, Parent = frame }, { Core.corner(0.5), Core.stroke("ink", 2) })
		make("Frame", { Position = UDim2.new(0, 0, side, if side == 0 then 3 else -6), Size = UDim2.new(1, 0, 0, 3), BackgroundColor3 = color, Parent = frame })
	end
	return { text = Core.color("text"), ground = Core.color("card"), sign = color }
end

function Banner.field(frame: GuiObject)
	frame.BackgroundColor3 = Core.color("card")
	Core.corner(shape().small).Parent = frame
	Core.stroke("wood", 2, "Inner").Parent = frame
end

function Banner.tab(base: GuiButton, chosen: boolean): any
	local ground = Core.color(if chosen then "main" else "wood")
	base.BackgroundColor3, base.BackgroundTransparency = ground, 0
	Core.corner(shape().small).Parent = base
	Core.stroke(if chosen then "gold" else "wood-40", 1.5, "Inner").Parent = base
	return { text = Core.on(ground) }
end

return Banner

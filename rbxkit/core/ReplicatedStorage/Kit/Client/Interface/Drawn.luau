--!strict
-- @part drawn | what screens need that are a thing of the world: free places, pieces that are a picture or draw themselves, goods as picture, model or sign | needs icons, interface-basic, interface-core, pictures
--
-- For screens from Figma and for windows without a frame (UI.window{ bare = true }):
--	local board = Drawn.board(body, 640, 340)                                              -- a canvas of 640 x 340 units that fits every screen
--	Drawn.frame(board, 0, 50, 640, 200, "main", { round = 12, line = "ink" })             -- x, y, width, height, colour
--	Drawn.piece(board, "Shop/Sign", 160, 0, 320, 70, {}, function(room) ... end)          -- the picture, or what the function draws
--	Drawn.thing(board, good, 20, 80, 116)                                                  -- good.picture, good.model, or good.icon
--	Drawn.fade({ { 0, "#FFE169" }, { 1, "#FFB21E", 0.5 } }, { turn = 90 })                  -- place, colour, transparency; top to bottom
--	Drawn.press(button, { press = fn, enabled = false, why = "100 more to go" })
-- It knows no single screen.
local Basic = require("./Basic")
local Core = require("./Core")
local Icons = require("../Icons")
local Pictures = require("../Pictures")

local make = Core.make

export type Screen = { root: Frame, parts: { [string]: any } }
export type Way = { turn: number?, kind: string?, scale: number?, offset: Vector2? }
export type Look = {
	name: string?, turn: number?, z: number?, clear: number?, round: any?, -- a number, or four: top left, top right, bottom right, bottom left
	line: any?, wide: number?, fade: { { any } }?, down: number?, shade: number?, clip: boolean?, class: string?, middle: boolean?, order: number?,
}
export type Words = {
	name: string?, font: string?, weight: string?, voice: string?, strong: boolean?, color: any?, line: any?, wide: number?, align: string?, turn: number?, z: number?, least: number?, top: boolean?, raw: boolean?, rich: boolean?,
	drop: any?, clear: number?,
}
-- What can be shown: a picture by name or address, a model out of the world, or a drawn sign.
export type Thing = { picture: string?, model: any?, icon: string?, a: any?, b: any?, [string]: any }

local Drawn = {}

----------------------------------------------------------------------------------------------- places

local function factor(parent: Instance?): number
	local at = parent
	while at and not at:IsA("LayerCollector") do
		local scale = at:GetAttribute("Board")
		if type(scale) == "number" then
			return scale
		end
		at = at.Parent
	end
	return 1
end

-- A canvas in the middle that keeps its units: smaller where there is no room, larger on tablets and monitors.
-- over: how far it may reach into the free strip beside Roblox's own buttons. shift: to the right, in units of the screen.
function Drawn.board(body: GuiObject, width: number, height: number, o: { over: number?, shift: number?, most: number?, side: number?, low: boolean? }?): Frame
	local how = o or {} :: any
	local units = Core.device.units
	local over = if Core.device.small then how.over or 0 else 0
	local k = math.min((units.X - 2 * (how.side or 8)) / width, (units.Y + over - 6) / height, if Core.device.small then 1 else how.most or 1.3)
	local board = make("Frame", {
		Name = "Board", AnchorPoint = Vector2.new(0.5, if how.low then 1 else 0.5), BackgroundTransparency = 1, Size = UDim2.fromOffset(width, height),
		Position = if how.low then UDim2.new(0.5, how.shift or 0, 1, 0) else UDim2.new(0.5, how.shift or 0, 0.5, -over / 2), Parent = body,
	}, { make("UIScale", { Scale = k }) })
	board:SetAttribute("Board", k)
	return board
end

-- A tap on the thing itself must not close the window behind it.
function Drawn.block(parent: GuiObject, x: number, y: number, width: number, height: number)
	make("TextButton", { Name = "Blocker", BackgroundTransparency = 1, Selectable = false, ZIndex = 0, Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(width, height), Parent = parent })
end

local function corners(round: any): UICorner
	if type(round) == "table" then
		return Drawn.corners(round[1], round[2], round[3], round[4])
	end
	return Core.corner(round)
end

local function dress(object: any, look: Look)
	if look.round then
		corners(look.round).Parent = object
	end
	if look.line then
		Core.stroke(look.line, look.wide or 3).Parent = object
	end
	if look.fade then
		Drawn.fade(look.fade, { turn = look.down or 90 }).Parent = object
	end
	if look.shade then
		make("UIShadow", { Color = "ink", Transparency = 0.45, Offset = UDim2.fromOffset(0, look.shade), BlurRadius = UDim.new(0, 0), Parent = object })
	end
end

local function place(object: any, x: number, y: number, width: number, height: number, look: Look)
	if look.turn or look.middle then -- turned things turn around their middle
		object.AnchorPoint, object.Position = Vector2.new(0.5, 0.5), UDim2.fromOffset(x + width / 2, y + height / 2)
	else
		object.Position = UDim2.fromOffset(x, y)
	end
	object.Size, object.Rotation = UDim2.fromOffset(width, height), look.turn or 0
	if look.z then
		object.ZIndex = look.z
	end
	if look.name then
		object.Name = look.name
	end
end

-- A box at a place. class = "TextButton" makes one that can be pressed.
function Drawn.frame(parent: Instance, x: number, y: number, width: number, height: number, color: any?, o: Look?): any
	local look: Look = o or {}
	local object = make(look.class or "Frame", { BackgroundColor3 = if look.fade then "#FFFFFF" else color or "ink", BackgroundTransparency = if color or look.fade then look.clear or 0 else 1, ClipsDescendants = look.clip or false })
	place(object, x, y, width, height, look)
	dress(object, look)
	object.Parent = parent
	return object
end

-- A piece of the scenery: the uploaded picture when there is one, else the function draws it into an empty box of the same size.
function Drawn.piece(parent: Instance, name: string, x: number, y: number, width: number, height: number, o: Look?, draw: ((Frame) -> ())?): any
	local look: Look = o or {}
	local address = Pictures.get(name)
	local object: any
	if address then
		object = make(if look.class == "TextButton" then "ImageButton" else "ImageLabel", { Image = address, ScaleType = Enum.ScaleType.Stretch })
	else
		object = make(look.class or "Frame", { BackgroundTransparency = 1, ClipsDescendants = look.clip or false })
	end
	object.Name = string.match(name, "([^/]+)$") or name
	place(object, x, y, width, height, look)
	if not address and draw then
		draw(object)
	end
	object.Parent = parent
	return object
end

----------------------------------------------------------------------------------------------- words

-- Words in a box: as large as `size`, smaller when they do not fit. top = true: a text of several lines that begins at the top.
function Drawn.words(parent: Instance, words: string, x: number, y: number, width: number, height: number, size: number, o: Words?): TextLabel
	local look: Words = o or {}
	local label = make("TextLabel", {
		Name = look.name or "Label", Text = words, TextSize = size, TextColor3 = look.color or "text", TextScaled = true, TextWrapped = true, RichText = look.rich or false, AutoLocalize = not look.raw, TextTransparency = look.clear or 0,
		FontFace = if look.font then Drawn.font(look.font, look.weight) else Core.font(look.voice or "text", look.strong),
		TextXAlignment = if look.align == "center" then Enum.TextXAlignment.Center elseif look.align == "right" then Enum.TextXAlignment.Right else Enum.TextXAlignment.Left,
		TextYAlignment = if look.top then Enum.TextYAlignment.Top else Enum.TextYAlignment.Center,
	}, { Core.fitted(look.least or 11, size, factor(parent)) })
	place(label, x, y, width, height, { turn = look.turn, z = look.z })
	if look.line then
		Core.outline(look.line, look.wide or math.clamp(size * 0.13, 2.2, 4.6)).Parent = label
	end
	if look.drop then
		make("UIShadow", { Mode = Enum.ApplyShadowMode.Text, Color = look.drop, Offset = UDim2.fromOffset(0, math.max(1.5, size * 0.08)), Parent = label })
	end
	label.Parent = parent
	return label
end

function Drawn.font(family: string, weight: string?, italic: boolean?): Font
	return Font.new(`rbxasset://fonts/families/{family}.json`, (Enum.FontWeight :: any)[weight or "Regular"], if italic then Enum.FontStyle.Italic else Enum.FontStyle.Normal)
end

----------------------------------------------------------------------------------------------- colours and lines

function Drawn.fade(stops: { { any } }, way: Way?): UIGradient
	local colors, clear, seen = {}, {}, false
	for _, stop in stops do
		table.insert(colors, ColorSequenceKeypoint.new(stop[1], Core.color(stop[2])))
		table.insert(clear, NumberSequenceKeypoint.new(stop[1], stop[3] or 0))
		seen = seen or stop[3] ~= nil
	end
	local how: Way = way or {}
	local gradient = make("UIGradient", { Color = ColorSequence.new(colors), Rotation = how.turn or 0, Scale = how.scale or 1, Offset = how.offset or Vector2.zero })
	if seen then
		gradient.Transparency = NumberSequence.new(clear)
	end
	if how.kind then
		gradient.Type = (Enum.GradientType :: any)[how.kind]
	end
	return gradient
end

-- A soft light behind a chosen thing. It takes no room and no clicks.
function Drawn.glow(parent: Instance, x: number, y: number, side: number, color: any, strength: number?, z: number?): Frame
	local clear = 1 - (strength or 0.8)
	local light = Drawn.frame(parent, x, y, side, side, "#FFFFFF", { name = "Glow", z = z })
	Drawn.fade({ { 0, color, clear }, { 0.45, color, 1 - (1 - clear) * 0.42 }, { 1, color, 1 } }, { kind = "Radial" }).Parent = light
	return light
end

-- top left, top right, bottom right, bottom left, as in Figma
function Drawn.corners(a: number, b: number, c: number, d: number): UICorner
	return make("UICorner", { TopLeftRadius = UDim.new(0, a), TopRightRadius = UDim.new(0, b), BottomRightRadius = UDim.new(0, c), BottomLeftRadius = UDim.new(0, d) })
end

-- long: one stitch with its gap
function Drawn.stitch(color: any, thickness: number, long: number, _share: number?): UIStroke
	return Core.stitch(color, thickness, long)
end

-- Gives a ready part of the kit the place it has in the design.
function Drawn.at(object: any, props: { [string]: any }): any
	for key, value in props do
		object[key] = value
	end
	return object
end

----------------------------------------------------------------------------------------------- goods

-- A model in a small window of its own: the thing itself, without any picture. The camera looks from the front, a little from above.
function Drawn.model(parent: Instance, model: Model, x: number, y: number, side: number, o: { turn: number?, close: number?, up: number?, z: number?, dark: boolean? }?): ViewportFrame
	local how = o or {} :: any
	local window = make("ViewportFrame", {
		Name = "Model", Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(side, side), Ambient = Color3.fromRGB(150, 150, 165), LightColor = Color3.fromRGB(255, 244, 225), LightDirection = Vector3.new(0.6, -1, 0.75), ZIndex = how.z or 1,
	})
	local copy = model:Clone()
	local at, size = copy:GetBoundingBox()
	local wide = math.max(size.Y, math.sqrt(size.X * size.X + size.Z * size.Z) * 0.86)
	local camera = Instance.new("Camera")
	camera.FieldOfView = 24
	local far = wide / 2 / math.tan(math.rad(12)) * (how.close or 1.08) + size.Z / 2
	local front = copy:GetPivot().Rotation * CFrame.Angles(0, math.rad(how.turn or -24), 0)
	local eye = at.Position + front:VectorToWorldSpace(Vector3.new(0, 0.28, -1).Unit) * far + Vector3.new(0, size.Y * (how.up or 0), 0)
	camera.CFrame = CFrame.lookAt(eye, at.Position + Vector3.new(0, size.Y * (how.up or 0), 0))
	if how.dark then
		window.ImageColor3 = Color3.new(0, 0, 0)
	end
	camera.Parent, copy.Parent, window.CurrentCamera = window, window, camera
	window.Parent = parent
	return window
end

-- The thing itself, as large as its box: picture, model, or its sign as a sticker with a light edge. dark: only its shadow (not found yet).
function Drawn.thing(parent: Instance, thing: Thing, x: number, y: number, side: number, o: { turn: number?, dark: any?, edge: any?, z: number?, share: number? }?): any
	local how = o or {} :: any
	local address = Pictures.get(thing.picture)
	if address then
		local label = make("ImageLabel", { Name = "Picture", Image = address, ScaleType = Enum.ScaleType.Fit })
		place(label, x, y, side, side, { turn = how.turn or 0, z = how.z })
		if how.dark then
			label.ImageColor3, label.ImageTransparency = Core.color(how.dark), 0.35
		end
		label.Parent = parent
		return label
	end
	local model: any = thing.model
	if type(model) == "function" then
		model = (model :: () -> any)()
	end
	if typeof(model) == "Instance" and model:IsA("Model") then
		return Drawn.model(parent, model, x, y, side, { z = how.z, dark = how.dark ~= nil })
	end
	local small = side * (how.share or 0.72)
	local box = Drawn.frame(parent, x, y, side, side, nil, { name = "Picture", turn = how.turn or 0, z = how.z })
	local icon: any
	if how.dark then
		icon = Icons.draw(thing.icon or "question", small, Core.color(how.dark), Core.color(how.dark):Lerp(Core.color("light"), 0.25))
	else
		local own = Icons.own[thing.icon or ""]
		local first = Core.color(thing.a or own or "main")
		icon = Icons.draw(thing.icon or "question", small, first, Core.color(thing.b or first:Lerp(Core.color("light"), 0.55)), Core.color(how.edge or "light"), 1.7)
	end
	icon.AnchorPoint, icon.Position, icon.Parent = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5), box
	return box
end

----------------------------------------------------------------------------------------------- buttons

export type Button = { press: (() -> ())?, enabled: boolean?, why: string?, sound: string?, name: string? }

-- A drawn button behaves like one: a little smaller under the finger, back with a spring, a sound, the call. A button that is off
-- shakes its head and says why.
function Drawn.press(button: any, call: any)
	local o: Button = if type(call) == "function" then { press = call } else call or {}
	local scale = make("UIScale", { Name = "Press", Parent = button })
	local look = {
		down = function(is: boolean)
			Core.move(scale, { Scale = if is then 0.94 else 1 }, "quick")
		end,
		over = function(is: boolean)
			if not Core.device.calm and Core.device.input == "mouse" then
				Core.move(scale, { Scale = if is then 1.04 else 1 }, "quick")
			end
		end,
	}
	Basic.pressable(button, look, o)
end

-- A box with a hard lower edge, light from the top left: the body of nearly every drawn button. Returns the frame for the words.
function Drawn.key(parent: Instance, x: number, y: number, width: number, height: number, color: any, o: Look?): (any, Frame)
	local look: Look = o or {}
	local base, round, deep = Core.color(color), look.round or 12, look.shade or 6
	local button = Drawn.frame(parent, x, y, width, height, base:Lerp(Core.color("ink"), 0.45), { class = look.class or "TextButton", name = look.name or "Button", round = round, line = look.line or "ink", wide = look.wide or 3, turn = look.turn, z = look.z })
	local light, dark = base:Lerp(Color3.new(1, 1, 1), 0.28), base
	local face = Drawn.frame(button, 0, 0, width, height - deep, nil, { name = "Face", round = round, fade = { { 0, light }, { 0.5, base:Lerp(Color3.new(1, 1, 1), 0.06) }, { 0.52, dark }, { 1, dark } } })
	Drawn.frame(face, 5, 3, width - 10, 3, "#FFFFFF", { round = 2, clear = 0.45 })
	return button, face
end

-- A sign and words in a row, in the middle of a box.
function Drawn.label(parent: Instance, width: number, height: number, words: string?, size: number, o: { icon: string?, picture: string?, side: number?, color: any?, line: any?, font: string?, weight: string?, last: boolean?, raw: boolean?, voice: string? }): Frame
	local side = o.side or size * 1.25
	local room = width - 12 - (if o.icon then side + 4 else 0)
	local row = make("Frame", { Name = "Label", BackgroundTransparency = 1, Size = UDim2.fromOffset(width, height), ZIndex = 3, Parent = parent }, { Core.list("across", 4, "center", "center") })
	if o.icon then
		local sign = Drawn.sign(row, o.icon, 0, 0, side, o.picture)
		sign.LayoutOrder = if o.last then 3 else 1
	end
	if words then
		local label = make("TextLabel", {
			Name = "Words", Text = words, TextSize = size, TextColor3 = o.color or "light", LayoutOrder = 2, AutoLocalize = not o.raw, Size = UDim2.fromOffset(0, height), AutomaticSize = Enum.AutomaticSize.X,
			FontFace = if o.font then Drawn.font(o.font, o.weight) else Core.font(o.voice or "title", true),
		})
		if o.line then
			Core.outline(o.line, math.clamp(size * 0.14, 2, 3.4)).Parent = label
		end
		label.Parent = row
		Core.squeeze(label, room)
	end
	return row
end

-- A small sign in its own colours: the uploaded one of the screen, else the drawn icon with a dark line.
function Drawn.sign(parent: Instance, icon: string, x: number, y: number, side: number, picture: string?): any
	local address = Pictures.get(picture)
	local sign: any
	if address then
		sign = make("ImageLabel", { Image = address, Size = UDim2.fromOffset(side, side), ScaleType = Enum.ScaleType.Fit })
	else
		sign = Basic.icon(icon, side)
	end
	sign.Name, sign.Position, sign.Parent = "Sign", UDim2.fromOffset(x, y), parent
	return sign
end

-- The money of the player beside a window that covers the HUD: only on a phone, in the strip at the top. Elsewhere the HUD stays.
function Drawn.purse(body: GuiObject, money: { { key: string, icon: string, picture: string? } })
	if not Core.device.small then
		return
	end
	local row = make("Frame", { Name = "Purse", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -4, 0, -46), Size = UDim2.fromOffset(0, 40), AutomaticSize = Enum.AutomaticSize.X, ZIndex = 8, Parent = body }, { Core.list("across", 14, "center", "end") })
	for _, one in money do
		local pair = make("Frame", { Name = "Money", BackgroundTransparency = 1, Size = UDim2.fromOffset(0, 40), AutomaticSize = Enum.AutomaticSize.X, Parent = row }, { Core.list("across", 4) })
		Drawn.sign(pair, one.icon, 0, 0, 34, one.picture).LayoutOrder = 1
		local label = make("TextLabel", { Name = "Amount", Text = "0", FontFace = Core.font("number", true), TextSize = Core.textSize(25, "number"), TextColor3 = "light", AutoLocalize = false, Size = UDim2.fromOffset(0, 36), AutomaticSize = Enum.AutomaticSize.X, LayoutOrder = 2, Parent = pair }, { Core.outline("ink", 3) })
		Core.follow(one.key, function(now)
			label.Text = Core.short(tonumber(now) or 0)
		end, label)
	end
end

return Drawn

--!strict
-- @part feel | the answer to an action: pop, squash, shake, hit stop, flash, numbers, counters, screen dim, vibration | needs clock, comfort, effects, sounds, sums
--
--	Feel.moment("hit", enemy, { number = 12 })        -- effect, sound, stop, shake, flash, push, number, rumble in one picture
--	Feel.pop(gui) or Feel.pop(part)                   -- grows by a quarter and comes back in 0.3 s
--	Feel.squash(model)     Feel.wobble(egg, 0.9)       -- presses flat and springs; shakes before it opens
--	Feel.shake(0.3)        Feel.stop(0.03)             -- strength from 0 to 1; seconds
--	Feel.count(label, 40, 90)                          -- the number in a label runs up and jumps
--	Feel.fly({ from = position, to = counter, count = 6, icon = "coin" })
--
-- Which answer for which action: data/feel.json and references/feel.md. All of it happens on this device only.
-- Shake, zoom and kicks follow the switch in the settings and stay away for players who asked for less motion.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local Clock = require("./Clock")
local Comfort = require("./Comfort")
local Effects = require("./Effects")
local Moments = require("./Lists/Moments")
local Sounds = require("./Sounds")
local Sums = require("./Sums")

export type Where = Vector3 | CFrame | Instance
export type NumberOptions = { kind: string?, color: Color3?, text: string?, over: number? }
export type MomentOptions = {
	number: (number | string)?, target: Instance?, color: Color3?, radius: number?, to: (Vector3 | Instance)?, from: Vector3?, effect: string?, strength: number?, after: (() -> ())?,
}
export type Flight = { from: Vector3 | GuiObject, to: GuiObject, count: number?, icon: string?, each: ((number) -> ())?, done: (() -> ())?, color: Color3? }

local Feel = {}
Feel.font = Font.fromEnum(Enum.Font.GothamBold) -- the game may set its own, for numbers in the world

----------------------------------------------------------------------------------------------- the camera

local FALL, MOST, TURN, RATE = 1.5, 0.9, math.rad(1.8), 22 -- trauma per second, studs, roll, changes per second
local trauma, spin = 0, 0
local kick, kickSpeed = Vector3.zero, Vector3.zero
local wide, wideSpeed = 0, 0
local laid: CFrame?, opened = nil, 0
local bound = false

-- The offset is taken away again before the camera script of the next picture reads its own place, so nothing adds up.
local function undo()
	local camera = Workspace.CurrentCamera
	if camera and laid then
		camera.CFrame *= laid:Inverse()
		camera.FieldOfView -= opened
	end
	laid, opened = nil, 0
end

local function lay(dt: number)
	local camera = Workspace.CurrentCamera
	if not camera then
		return
	end
	local real = math.min(dt, 0.1)
	trauma = math.max(0, trauma - FALL * real)
	spin += RATE * real
	local x, vx = Sums.spring(kick.X, kickSpeed.X, 0, 380, 0.6, real)
	local y, vy = Sums.spring(kick.Y, kickSpeed.Y, 0, 380, 0.6, real)
	local z, vz = Sums.spring(kick.Z, kickSpeed.Z, 0, 380, 0.6, real)
	kick, kickSpeed = Vector3.new(x, y, z), Vector3.new(vx, vy, vz)
	wide, wideSpeed = Sums.spring(wide, wideSpeed, 0, 140, 1, real)
	local how = Comfort.motion()
	local strong = trauma * trauma * how
	if strong < 0.0005 and kick.Magnitude < 0.002 and math.abs(wide) < 0.02 then
		return
	end
	laid = CFrame.new(MOST * strong * Sums.wander(spin, 1) + kick.X * how, MOST * strong * Sums.wander(spin, 2) + kick.Y * how, kick.Z * how)
		* CFrame.Angles(TURN * 0.5 * strong * Sums.wander(spin, 3), TURN * 0.5 * strong * Sums.wander(spin, 4), TURN * strong * Sums.wander(spin, 5))
	camera.CFrame *= laid
	local before = camera.FieldOfView
	camera.FieldOfView = math.clamp(before + wide * how, 20, 110)
	opened = camera.FieldOfView - before
end

local function hold()
	if not bound then
		bound = true
		RunService:BindToRenderStep("KitFeelUndo", Enum.RenderPriority.Camera.Value - 5, undo)
		RunService:BindToRenderStep("KitFeel", Enum.RenderPriority.Camera.Value + 5, lay)
	end
end

-- Strength from 0 to 1. Blows in a row add up, but never above 1.
function Feel.shake(strength: number)
	hold()
	trauma = math.min(1, trauma + math.max(strength, 0))
end

-- A single push of the view, for instance against the shot. direction in the view: x right, y up, z back.
function Feel.kick(direction: Vector3)
	hold()
	kickSpeed += direction * 12
end

-- Opens (above 0) or narrows (below 0) the view for a moment, in degrees.
function Feel.zoom(degrees: number)
	hold()
	wideSpeed += math.clamp(degrees, -12, 12) * 32
end

function Feel.stop(seconds: number)
	Clock.stop(seconds)
end

----------------------------------------------------------------------------------------------- things and buttons

type Shape = { thing: Instance, parts: { { part: BasePart, size: Vector3, offset: CFrame } }, foot: CFrame, scale: UIScale?, base: number, flat: number, flatSpeed: number, shaken: number, shakes: number, lean: CFrame, began: number, jump: number, strength: number, over: (() -> ())? }
local shapes: { [Instance]: Shape } = {}
local running = false

local function remember(thing: Instance): Shape
	local shape = shapes[thing]
	if shape then
		return shape
	end
	shape = { thing = thing, parts = {}, foot = CFrame.identity, base = 1, flat = 0, flatSpeed = 0, shaken = 0, shakes = 0, lean = CFrame.identity, began = 0, jump = 0, strength = 0 } :: Shape
	if thing:IsA("GuiObject") then
		local scale = thing:FindFirstChild("PopScale") or thing:FindFirstChildOfClass("UIScale")
		if not scale then
			local new = Instance.new("UIScale")
			new.Name, new.Parent = "PopScale", thing
			scale = new
		end
		shape.scale, shape.base = scale :: UIScale, (scale :: UIScale).Scale
	elseif thing:IsA("PVInstance") then
		-- The foot stays where it is: a pressed box does not float.
		local list: { Instance } = if thing:IsA("Model") then thing:GetDescendants() else { thing }
		local low = math.huge
		for _, part in list do
			if part:IsA("BasePart") and #shape.parts < 80 then
				local s, r = part.Size / 2, part.CFrame
				low = math.min(low, part.Position.Y - (math.abs(r.RightVector.Y) * s.X + math.abs(r.UpVector.Y) * s.Y + math.abs(r.LookVector.Y) * s.Z))
			end
		end
		local middle = (thing :: PVInstance):GetPivot().Position
		shape.foot = CFrame.new(middle.X, if low == math.huge then middle.Y else low, middle.Z)
		for _, part in list do
			if part:IsA("BasePart") and #shape.parts < 80 then
				table.insert(shape.parts, { part = part, size = part.Size, offset = shape.foot:ToObjectSpace(part.CFrame) })
			end
		end
	end
	shapes[thing] = shape
	return shape
end

local function draw(shape: Shape, x: number, y: number)
	if shape.scale then
		shape.scale.Scale = shape.base * (x + y) / 2
		return
	end
	local foot = shape.foot * shape.lean
	for _, one in shape.parts do
		local r = one.offset
		-- The size changes along the axis of the part that stands most upright, so tilted parts keep their form.
		local up = math.abs(r.UpVector.Y)
		local side, back = math.abs(r.RightVector.Y), math.abs(r.LookVector.Y)
		local size = one.size
		if up >= side and up >= back then
			size *= Vector3.new(x, y, x)
		elseif side >= back then
			size *= Vector3.new(y, x, x)
		else
			size *= Vector3.new(x, x, y)
		end
		one.part.Size = size
		one.part.CFrame = foot * CFrame.new(r.Position * Vector3.new(x, y, x)) * r.Rotation
	end
end

local function everyPicture(dt: number, now: number)
	for thing, shape in shapes do
		if thing.Parent == nil and thing ~= game then
			shapes[thing] = nil
			continue
		end
		local x, y = 1, 1
		local busy = false
		local age = now - shape.began
		if shape.jump > 0 then
			if age < shape.jump * 2 then
				local up = if age < shape.jump then Sums.ease("quadOut", age / shape.jump) else 1 - Sums.ease("quadInOut", age / shape.jump - 1)
				x += shape.strength * up
				y += shape.strength * up
				busy = true
			else
				shape.jump = 0
			end
		end
		if math.abs(shape.flat) > 0.002 or math.abs(shape.flatSpeed) > 0.02 then
			shape.flat, shape.flatSpeed = Sums.spring(shape.flat, shape.flatSpeed, 0, 320, 0.28, dt)
			y *= 1 - shape.flat
			x *= 1 / math.sqrt(math.max(1 - shape.flat, 0.3)) -- what goes down goes to the sides
			busy = true
		end
		if shape.shaken > now then
			local left = shape.shaken - now
			local hard = shape.shakes * math.clamp(1.6 - left, 0.35, 1.6) / 1.6 -- grows towards the end
			shape.lean = CFrame.Angles(hard * 0.5 * math.sin(now * 41), 0, hard * math.sin(now * 34))
			if shape.scale and thing:IsA("GuiObject") then
				thing.Rotation = math.deg(hard) * math.sin(now * 34)
			end
			busy = true
		elseif shape.shakes > 0 then
			shape.shakes, shape.lean = 0, CFrame.identity
			if thing:IsA("GuiObject") then
				thing.Rotation = 0
			end
			local over = shape.over
			shape.over = nil
			if over then
				task.spawn(over)
			end
			busy = shapes[thing] ~= shape or shape.jump > 0 or shape.flat ~= 0
		end
		draw(shape, x, y)
		if not busy then
			shapes[thing] = nil -- back to the exact sizes of the beginning
		end
	end
end

local function animate(thing: Instance): Shape
	if not running then
		running = true
		Clock.each(everyPicture, 12)
	end
	return remember(thing)
end

-- Grows and comes back: 1 to 1.25 in 0.15 s and back. For counters, buttons, badges and things in the world.
function Feel.pop(thing: Instance, strength: number?, seconds: number?)
	local shape = animate(thing)
	shape.began, shape.jump, shape.strength = Clock.now, seconds or 0.15, (strength or 0.25) * (if Comfort.calm then 0.4 else 1)
end

-- From nothing to full size with a small overshoot: a thing appears. Needs 0.35 s.
function Feel.appear(thing: Instance, seconds: number?)
	local shape = animate(thing)
	local long = seconds or 0.35
	local parts = shape
	local began = Clock.now
	local leave: () -> ()
	shape.jump, shape.flat = 0, 0
	leave = Clock.each(function(_dt, now)
		local t = (now - began) / long
		if t >= 1 or thing.Parent == nil then
			draw(parts, 1, 1)
			leave()
			return
		end
		local k = math.max(Sums.ease("backOut", t), 0.02)
		draw(parts, k, k)
	end, 13)
	draw(parts, 0.02, 0.02)
end

-- Presses flat by a share (0.2 = a fifth) and lets it spring. Only for things that stand still, not for characters.
function Feel.squash(thing: Instance, share: number?)
	local shape = animate(thing)
	shape.flat = math.clamp(shape.flat + (share or 0.2), -0.6, 0.6)
end

-- Shakes a thing before something happens (egg, chest, gift), harder towards the end. after runs when it is over.
function Feel.wobble(thing: Instance, seconds: number?, strength: number?, after: (() -> ())?)
	local shape = animate(thing)
	shape.shaken = Clock.now + (seconds or 0.9)
	shape.shakes = (strength or 0.22) * (if Comfort.calm then 0.35 else 1)
	shape.over = after
end

-- The thing jumps back from a blow and returns: out in 0.06 s, waits, back in 0.18 s. Moves only the picture on this device.
function Feel.push(thing: PVInstance, direction: Vector3, studs: number?, out: number?, wait: number?, back: number?)
	local far, a, b, c = studs or 0.6, out or 0.06, wait or 0.12, back or 0.18
	local flat = direction * Vector3.new(1, 0, 1)
	if flat.Magnitude < 1e-3 then
		return
	end
	local way = flat.Unit * far
	local began, laidOut = Clock.now, Vector3.zero
	local leave: () -> ()
	leave = Clock.each(function(_dt, now)
		local t = now - began
		if t >= a + b + c or thing.Parent == nil then
			if thing.Parent then
				thing:PivotTo(thing:GetPivot() - laidOut)
			end
			leave()
			return
		end
		local k = if t < a then Sums.ease("quadOut", t / a) elseif t < a + b then 1 else 1 - Sums.ease("quadInOut", (t - a - b) / c)
		thing:PivotTo(thing:GetPivot() - laidOut + way * k)
		laidOut = way * k
	end, 14)
end

----------------------------------------------------------------------------------------------- light: flash, dim, tint

local flashes: { [Instance]: { number } } = {}
local screen: ScreenGui

local function gui(): ScreenGui
	if not screen then
		screen = Instance.new("ScreenGui")
		screen.Name, screen.DisplayOrder, screen.IgnoreGuiInset, screen.ResetOnSpawn = "ScreenEffects", 5, true, false
		screen.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	end
	return screen
end

-- The hit thing lights up for a few pictures. At most three times a second: more can hurt people.
function Feel.flash(thing: Instance, color: Color3?, seconds: number?)
	local now = Clock.real
	local list = flashes[thing] or {}
	flashes[thing] = list
	while list[1] and now - list[1] > 1 do
		table.remove(list, 1)
	end
	if #list >= 3 then
		return
	end
	table.insert(list, now)
	local glow = Instance.new("Highlight")
	glow.Name, glow.FillColor, glow.FillTransparency, glow.OutlineTransparency = "Flash", color or Color3.new(1, 0.94, 0.84), 0.1, 1
	glow.DepthMode = Enum.HighlightDepthMode.Occluded
	glow.Adornee = thing
	glow.Parent = Workspace
	local began, long = Clock.real, math.max(seconds or 0.035, 0.03)
	local leave: () -> ()
	leave = Clock.each(function() -- on the real clock: the flash must not stand still during a hit stop
		local t = Clock.real - began
		glow.FillTransparency = if t < long then 0.1 else math.min(1, 0.1 + (t - long) / 0.09)
		if t > long + 0.09 or thing.Parent == nil then
			glow:Destroy()
			leave()
			if thing.Parent == nil then
				flashes[thing] = nil
			end
		end
	end, 14)
end

local veil: Frame?, veilUntil, veilShare = nil, 0, 0
local function drawVeil(dt: number)
	local frame = veil :: Frame
	local wanted = if Clock.real < veilUntil then veilShare else 0
	local now = 1 - frame.BackgroundTransparency
	local speed = if wanted > now then dt / 0.05 else dt / 0.5
	local next = now + math.clamp(wanted - now, -speed * veilShare, speed * veilShare)
	frame.BackgroundTransparency = 1 - next
	frame.Visible = next > 0.005
end

-- Darkens the picture behind a big moment: rises in 0.05 s, stays, goes within half a second.
function Feel.dim(share: number?, seconds: number?)
	if not veil then
		local frame = Instance.new("Frame")
		frame.Name, frame.Size, frame.BackgroundColor3, frame.BackgroundTransparency, frame.BorderSizePixel = "Dim", UDim2.fromScale(1, 1), Color3.new(), 1, 0
		frame.Active, frame.ZIndex = false, 1
		frame.Parent = gui()
		veil = frame
		Clock.each(function(dt)
			if veilShare > 0 then
				drawVeil(math.max(dt, 1 / 120))
			end
		end, 14)
	end
	veilShare, veilUntil = math.clamp(share or 0.35, 0, 0.7), Clock.real + (seconds or 0.8)
end

-- The edges of the screen take a colour: hurt, poisoned, frozen. Four soft bands, no picture needed.
function Feel.tint(color: Color3?, share: number?, seconds: number?)
	local holder = Instance.new("Frame")
	holder.Name, holder.Size, holder.BackgroundTransparency, holder.Active = "Tint", UDim2.fromScale(1, 1), 1, false
	local bands: { Frame } = {}
	for _, one in { { 0, UDim2.fromScale(0.24, 1), Vector2.zero }, { 180, UDim2.fromScale(0.24, 1), Vector2.new(1, 0) }, { 90, UDim2.fromScale(1, 0.26), Vector2.zero }, { -90, UDim2.fromScale(1, 0.26), Vector2.new(0, 1) } } do
		local band, fade = Instance.new("Frame"), Instance.new("UIGradient")
		band.Size, band.AnchorPoint, band.Position = one[2] :: UDim2, one[3] :: Vector2, UDim2.fromScale((one[3] :: Vector2).X, (one[3] :: Vector2).Y)
		band.BackgroundColor3, band.BorderSizePixel, band.Active = color or Color3.fromHex("#D8262C"), 0, false
		fade.Rotation = one[1] :: number
		fade.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.45, 0.72), NumberSequenceKeypoint.new(1, 1) })
		fade.Parent = band
		band.Parent = holder
		table.insert(bands, band)
	end
	holder.Parent = gui()
	local began, long, strong = Clock.real, seconds or 0.45, share or 0.55
	local leave: () -> ()
	leave = Clock.each(function()
		local t = (Clock.real - began) / long
		local k = if t < 0.12 then t / 0.12 else 1 - Sums.ease("quadIn", (t - 0.12) / 0.88)
		for _, band in bands do
			band.BackgroundTransparency = 1 - strong * math.clamp(k, 0, 1)
		end
		if t >= 1 then
			holder:Destroy()
			leave()
		end
	end, 14)
end

----------------------------------------------------------------------------------------------- numbers

-- look = { colour, size against the others, seconds it stays }
local LOOKS: { [string]: { any } } = {
	plain = { "#FFFFFF", 1, 0.55 }, big = { "#FFE27A", 1.25, 0.75 }, crit = { "#FFC53D", 1.25, 0.75 }, gain = { "#FFE27A", 0.95, 0.7 }, heal = { "#7BE38B", 1, 0.7 }, hurt = { "#FF6B5E", 1.05, 0.6 },
}
type Sign = { board: BillboardGui, label: TextLabel, holder: Attachment, busy: boolean }
local signs: { Sign } = {}
local shown: { [Instance]: { fade: () -> () } } = {}

local function sign(): Sign
	for _, one in signs do
		if not one.busy then
			return one
		end
	end
	local holder, board, label, line, scale = Instance.new("Attachment"), Instance.new("BillboardGui"), Instance.new("TextLabel"), Instance.new("UIStroke"), Instance.new("UIScale")
	board.Name, board.Size, board.AlwaysOnTop, board.LightInfluence, board.MaxDistance, board.ClipsDescendants = "NumberPopup", UDim2.fromOffset(220, 60), true, 0, 160, false
	label.Size, label.BackgroundTransparency, label.TextSize = UDim2.fromScale(1, 1), 1, 30
	line.Thickness, line.Color, line.Transparency = 2.5, Color3.fromHex("#2A1E1A"), 0
	scale.Parent, line.Parent, label.Parent = label, label, board
	holder.Name, holder.Parent = "NumberPopup", Workspace.Terrain
	board.Adornee, board.Parent = holder, gui().Parent
	local one: Sign = { board = board, label = label, holder = holder, busy = false }
	table.insert(signs, one)
	return one
end

local function spot(where: Where): Vector3
	if typeof(where) == "Vector3" then
		return where
	elseif typeof(where) == "CFrame" then
		return where.Position
	elseif (where :: Instance):IsA("Model") then
		local box, size = (where :: Model):GetBoundingBox()
		return box.Position + Vector3.new(0, size.Y / 2 - 0.5, 0)
	elseif (where :: Instance):IsA("Attachment") then
		return (where :: Attachment).WorldPosition
	end
	return ((where :: any) :: PVInstance):GetPivot().Position
end

-- A number rises from a place. Numbers above 999 get short (1.2K). A new one at the same thing pushes the old one away.
function Feel.number(where: Where, value: number | string, options: NumberOptions?)
	if not Comfort.get("numbers") then
		return
	end
	local o: NumberOptions = options or {}
	local look = LOOKS[o.kind or "plain"] or LOOKS.plain
	local one = sign()
	one.busy = true
	local label, stroke, scale = one.label, one.label:FindFirstChildOfClass("UIStroke") :: UIStroke, one.label:FindFirstChildOfClass("UIScale") :: UIScale
	label.FontFace = Feel.font
	label.Text = o.text or (if type(value) == "number" then (if o.kind == "gain" or o.kind == "heal" then "+" else "") .. Sums.short(value) else value)
	label.TextColor3 = o.color or Color3.fromHex(look[1])
	one.holder.WorldPosition = spot(where) + Vector3.new(math.random() * 1.2 - 0.6, o.over or 0.6, 0)
	one.board.Enabled = true
	local began, stay = Clock.now, look[3] :: number
	local leaving: number? = nil
	local home = one.holder.WorldPosition
	if typeof(where) == "Instance" then
		if shown[where] then
			shown[where].fade()
		end
		shown[where] = { fade = function()
			leaving = leaving or Clock.now
		end }
	end
	local leave: () -> ()
	leave = Clock.each(function(_dt, now)
		local t = now - began
		local grown = if t < 0.12 then Sums.ease("backOut", t / 0.12) else 1
		scale.Scale = (look[2] :: number) * math.max(grown, 0.1) * (if o.kind == "crit" and t < 0.2 then 1.5 - 0.5 * math.min(t / 0.2, 1) else 1)
		one.holder.WorldPosition = home + Vector3.new(0, 2.2 * Sums.ease("cubicOut", t / (stay + 0.2)), 0)
		if t > stay then
			leaving = leaving or now
		end
		local gone = if leaving then math.clamp((now - leaving) / 0.12, 0, 1) else 0
		label.TextTransparency, stroke.Transparency = gone, gone
		if gone >= 1 then
			one.busy, one.board.Enabled = false, false
			leave()
		end
	end, 14)
end

local counts: { [Instance]: number } = {}
-- The number in a label runs from a to b in half a second and jumps at the end. as = own way to write it.
function Feel.count(label: TextLabel | TextButton, from: number, to: number, seconds: number?, as: ((number) -> string)?)
	local mine = (counts[label] or 0) + 1
	counts[label] = mine
	local began, long, write = Clock.now, seconds or 0.5, as or Sums.short
	local ticked = 0
	local leave: () -> ()
	leave = Clock.each(function(_dt, now)
		if counts[label] ~= mine or label.Parent == nil then
			leave()
			return
		end
		local t = math.clamp((now - began) / long, 0, 1)
		label.Text = write(math.round(from + (to - from) * Sums.ease("quintOut", t)))
		if t < 0.8 and now - ticked > 0.07 and math.abs(to - from) > 3 then
			ticked = now
			Sounds.play("tick", nil, { volume = 0.6, speed = 1 + 0.4 * t })
		end
		if t >= 1 then
			counts[label] = nil
			leave()
			if to > from then
				Feel.pop(label)
			end
		end
	end, 14)
end

-- Little icons fly from a place in the world (or from another gui) to a counter: 1 s each, the next one 0.15 s later, at most 10.
function Feel.fly(o: Flight)
	local target, camera = o.to, Workspace.CurrentCamera
	local many = math.clamp(o.count or 5, 1, 10)
	local layer = gui()
	local start: Vector2
	if typeof(o.from) == "Vector3" then
		local at = (camera :: Camera):WorldToViewportPoint(o.from)
		start = Vector2.new(at.X, at.Y)
	else
		local from = o.from :: GuiObject
		start = from.AbsolutePosition + from.AbsoluteSize / 2 + Vector2.new(0, 58)
	end
	local UI = script.Parent and script.Parent:FindFirstChild("UI")
	local arrived = 0
	for i = 1, many do
		Clock.after((i - 1) * 0.15, function()
			local icon: GuiObject
			if o.icon and UI then
				icon = ((require :: any)(UI) :: any).icon(o.icon, 34)
			else
				local dot, round, line = Instance.new("Frame"), Instance.new("UICorner"), Instance.new("UIStroke")
				dot.Size, dot.BackgroundColor3, dot.BorderSizePixel = UDim2.fromOffset(24, 24), o.color or Color3.fromHex("#FFC53D"), 0
				round.CornerRadius, round.Parent = UDim.new(1, 0), dot
				line.Thickness, line.Color, line.Parent = 2, Color3.fromHex("#8A5A12"), dot
				icon = dot
			end
			icon.AnchorPoint, icon.ZIndex = Vector2.new(0.5, 0.5), 20
			icon.Parent = layer
			local out = start + Vector2.new(math.random(-70, 70), math.random(-90, -20))
			local began = Clock.now
			local leave: () -> ()
			leave = Clock.each(function(_dt, now)
				local t = math.clamp((now - began) / (if Comfort.calm then 0.4 else 0.8), 0, 1)
				local goal = target.AbsolutePosition + target.AbsoluteSize / 2 + Vector2.new(0, 58)
				local first = start:Lerp(out, Sums.ease("quadOut", math.min(t / 0.35, 1)))
				local at = first:Lerp(goal, Sums.ease("quadIn", math.clamp((t - 0.25) / 0.75, 0, 1)))
				icon.Position = UDim2.fromOffset(at.X, at.Y)
				if t >= 1 then
					leave()
					icon:Destroy()
					arrived += 1
					Feel.pop(target, 0.18, 0.08)
					Sounds.play("coin", nil, { volume = 0.7 })
					if o.each then
						o.each(arrived)
					end
					if arrived == many and o.done then
						o.done()
					end
				end
			end, 14)
		end)
	end
end

----------------------------------------------------------------------------------------------- vibration

local RUMBLES: { [string]: Enum.HapticEffectType } = { click = Enum.HapticEffectType.UIClick, soft = Enum.HapticEffectType.GameplayCollision, strong = Enum.HapticEffectType.GameplayExplosion, notice = Enum.HapticEffectType.UINotification }
local motors: { [string]: HapticEffect } = {}
local rumbled = 0

-- click, soft, strong, notice. Phones and gamepads only; elsewhere nothing happens.
function Feel.rumble(kind: string)
	local how = RUMBLES[kind]
	if not how then
		error(`There is no vibration "{kind}": click, soft, strong, notice`, 2)
	end
	if not Comfort.get("rumble") or Clock.real - rumbled < 0.06 then
		return
	end
	rumbled = Clock.real
	local motor = motors[kind]
	if not motor then
		motor = Instance.new("HapticEffect")
		motor.Name, motor.Type = `Kit{kind}`, how
		motor.Parent = Workspace
		motors[kind] = motor
	end
	motor:Play()
end

----------------------------------------------------------------------------------------------- one call for the whole answer

-- where = the place or the thing that is hit, taken, placed. target = the thing when where is only a place.
-- from = where the blow came from (for the push); strength = 0.5 for half of everything; after = when a chest has opened.
function Feel.moment(name: string, where: Where?, options: MomentOptions?)
	local m = Moments[name]
	if not m then
		local names = {}
		for one in Moments do
			table.insert(names, one)
		end
		table.sort(names)
		error(`There is no moment "{name}": {table.concat(names, ", ")}`, 2)
	end
	local o: MomentOptions = options or {}
	local character = Players.LocalPlayer.Character
	local at: Where = where or character or Vector3.zero
	local thing = o.target or (if typeof(at) == "Instance" then at else nil)
	local strength = o.strength or 1
	local button = typeof(at) == "Instance" and at:IsA("GuiObject") -- on the screen: no place in the world, so no effect there
	local place = if button then Vector3.zero else spot(at)
	if m.near then
		local camera = Workspace.CurrentCamera
		local far = if camera then (camera.CFrame.Position - place).Magnitude else 0
		strength *= math.clamp(1 - far / m.near, 0, 1)
	end

	local function answer()
		local effect = o.effect or m.effect
		if effect and not button then
			Effects.play(effect, at, { radius = o.radius or m.radius, color = o.color, to = o.to, mine = true, sound = if m.sound then false else nil })
		end
		if m.sound then
			Sounds.play(m.sound, if effect and not button then place else nil)
		end
		if m.stop then
			Feel.stop(m.stop * math.min(strength, 1))
		end
		if m.shake and strength > 0.02 then
			Feel.shake(m.shake * strength)
		end
		if m.zoom and strength > 0.1 then
			Feel.zoom(m.zoom * strength)
		end
		if m.dim then
			Feel.dim(m.dim[1], m.dim[2])
		end
		if m.tint then
			Feel.tint(Color3.fromHex(m.tint[1]), m.tint[2], m.tint[3])
		end
		if o.number and not button then
			Feel.number(at, o.number, { kind = m.number or "plain", color = o.color })
		end
		if m.rumble then
			Feel.rumble(m.rumble)
		end
		if thing then
			if m.flash then
				Feel.flash(thing, Color3.fromHex(m.flash[1]), m.flash[2])
			end
			if m.push and thing:IsA("PVInstance") and not (thing :: any):FindFirstChildOfClass("Humanoid") then
				local from = o.from or (if character then character:GetPivot().Position else place - Vector3.zAxis)
				Feel.push(thing :: PVInstance, place - from, m.push[1] * strength, m.push[2], m.push[3], m.push[4])
			end
			if m.pop then
				Feel.pop(thing, m.pop)
			end
			if m.squash then
				Feel.squash(thing, m.squash)
			end
			if m.shy and thing:IsA("GuiObject") then
				Feel.wobble(thing, m.shy, 0.09)
			end
		end
		if o.after then
			o.after()
		end
	end

	if m.wobble and thing then
		Feel.wobble(thing, m.wobble[1], m.wobble[2], answer)
	else
		answer()
	end
end

-- For tests: how much the camera is moved now.
function Feel.state(): { trauma: number, offset: CFrame?, shapes: number }
	local count = 0
	for _ in shapes do
		count += 1
	end
	return { trauma = trauma, offset = laid, shapes = count }
end

return Feel

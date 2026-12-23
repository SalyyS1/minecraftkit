--!strict
-- @part cameramoves | moves the camera: flights, first look at the world, shop view, boss entrance, other angles, photo mode | needs clock, comfort, effects, feel, sounds, sums
--
--	CameraMoves.fly({ points = { { at = a, look = b }, { at = c, look = d, text = "The harbour" } }, time = 9, done = start })
--	CameraMoves.tour({ done = start })              -- first visit: flies along the View marks of the world, the player may skip
--	CameraMoves.show(stall)   CameraMoves.back()    -- in front of a counter, a pet, a wardrobe; and home again
--	CameraMoves.entrance(boss, { name = "The Tide King" })
--	CameraMoves.view("top")                         -- normal, shoulder, top, side, iso, first
--	CameraMoves.photo({ at = a, look = b })         -- everything of the screen hidden, for pictures; back() ends it
--
-- The camera always comes back: at the end, when the player skips, dies or leaves, when a target disappears, and after a limit of time.
-- Players who asked for less motion get still pictures with a soft cut instead of flights.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")
local Clock = require("./Clock")
local Comfort = require("./Comfort")
local Effects = require("./Effects")
local Feel = require("./Feel")
local Sounds = require("./Sounds")
local Sums = require("./Sums")

export type Point = { at: Vector3, look: Vector3, text: string?, fov: number? }
export type Flight = { points: { Point | CFrame }, time: number?, skip: boolean?, bars: boolean?, done: ((whole: boolean) -> ())? }
export type Views = "normal" | "shoulder" | "top" | "side" | "iso" | "first"

local CameraMoves = {}

local BIND = "KitCamera"
local mine: { stop: (whole: boolean) -> () }? = nil -- what holds the camera now
local plain: { fov: number, least: number, most: number }? = nil

local function camera(): Camera
	return Workspace.CurrentCamera :: Camera
end

local function body(): (Model?, Humanoid?)
	local character = Players.LocalPlayer.Character
	return character, character and character:FindFirstChildOfClass("Humanoid") or nil
end

-- Takes the camera out of the hands of Roblox. step(dt) gives the place for each picture; nil = give it back.
local function hold(step: (dt: number) -> (CFrame?, number?), over: ((whole: boolean) -> ())?): (whole: boolean) -> ()
	if mine then
		mine.stop(false)
	end
	local view = camera()
	local before = view.FieldOfView
	view.CameraType = Enum.CameraType.Scriptable
	local ended = false
	local me: { stop: (whole: boolean) -> () }
	local died: RBXScriptConnection?
	local function stop(whole: boolean)
		if ended then
			return
		end
		ended = true
		RunService:UnbindFromRenderStep(BIND)
		if died then
			died:Disconnect()
		end
		if mine == me then
			mine = nil
		end
		local now = camera()
		now.CameraType = Enum.CameraType.Custom
		now.FieldOfView = before
		local _, human = body()
		if human then
			now.CameraSubject = human
		end
		if over then
			task.spawn(over, whole)
		end
	end
	me = { stop = stop }
	mine = me
	local _, human = body()
	died = if human then human.Died:Connect(function()
		stop(false)
	end) else nil
	RunService:BindToRenderStep(BIND, Enum.RenderPriority.Camera.Value + 1, function(dt)
		local ok, place, fov = pcall(step, dt)
		if ended then
			return -- the step itself has ended it (the player skipped): do not take the camera again
		end
		if not ok or not place then
			if not ok then
				warn(`CameraMoves stopped: {place}`)
			end
			stop(ok)
			return
		end
		local now = camera()
		now.CameraType = Enum.CameraType.Scriptable -- a respawn sets it back
		now.CFrame = place
		now.FieldOfView = fov or before
	end)
	return stop
end

----------------------------------------------------------------------------------------------- film bars, words, skip

local film: { gui: ScreenGui, top: Frame, low: Frame, words: TextLabel, skip: GuiObject?, black: Frame, press: (() -> ())? }?

local function theatre()
	if film then
		return film
	end
	local gui = Instance.new("ScreenGui")
	gui.Name, gui.DisplayOrder, gui.IgnoreGuiInset, gui.ResetOnSpawn, gui.Enabled = "Cutscene", 80, true, false, false
	local function frame(name: string, anchor: Vector2, at: UDim2, size: UDim2): Frame
		local one = Instance.new("Frame")
		one.Name, one.AnchorPoint, one.Position, one.Size, one.BackgroundColor3, one.BorderSizePixel = name, anchor, at, size, Color3.fromHex("#0C0A0E"), 0
		one.Parent = gui
		return one
	end
	local top = frame("Top", Vector2.new(0, 0), UDim2.fromScale(0, 0), UDim2.fromScale(1, 0))
	local low = frame("Low", Vector2.new(0, 1), UDim2.fromScale(0, 1), UDim2.fromScale(1, 0))
	local black = frame("Black", Vector2.zero, UDim2.fromScale(0, 0), UDim2.fromScale(1, 1))
	black.BackgroundTransparency, black.ZIndex = 1, 5
	local words = Instance.new("TextLabel")
	words.AnchorPoint, words.Position, words.Size, words.BackgroundTransparency = Vector2.new(0.5, 1), UDim2.fromScale(0.5, 0.87), UDim2.new(0.9, 0, 0, 60), 1
	words.TextColor3, words.TextSize, words.TextTransparency, words.FontFace, words.ZIndex = Color3.fromHex("#FFF6E4"), 34, 1, Feel.font, 6
	local line = Instance.new("UIStroke")
	line.Thickness, line.Color, line.Transparency = 2.5, Color3.fromHex("#1A1210"), 1
	line.Parent, words.Parent = words, gui
	local made = { gui = gui, top = top, low = low, words = words, black = black, skip = nil :: GuiObject?, press = nil :: (() -> ())? }
	film = made
	local UI = script.Parent and script.Parent:FindFirstChild("UI")
	local function pressed()
		if made.press then
			made.press()
		end
	end
	local button: any
	if UI then
		local ok, one = pcall(function()
			local made_ = ((require :: any)(UI) :: any).button({ text = "Skip", kind = "plain", press = pressed })
			return if typeof(made_) == "Instance" then made_ else made_.frame or made_.gui
		end)
		button = if ok and typeof(one) == "Instance" then one else nil
	end
	if not button then
		local own, round = Instance.new("TextButton"), Instance.new("UICorner")
		own.Text, own.TextSize, own.FontFace, own.Size = "Skip", 20, Feel.font, UDim2.fromOffset(110, 48)
		own.BackgroundColor3, own.BackgroundTransparency, own.TextColor3 = Color3.fromHex("#1A1210"), 0.35, Color3.fromHex("#FFF6E4")
		round.CornerRadius, round.Parent = UDim.new(0, 12), own
		own.Activated:Connect(pressed)
		button = own
	end
	button.Name, button.AnchorPoint, button.Position, button.ZIndex = "Skip", Vector2.new(1, 1), UDim2.new(1, -24, 1, -24), 7
	button.Parent = gui
	made.skip = button
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	return made
end

local function wordsAt(k: number)
	if film then
		film.words.TextTransparency = 1 - k
		local line = film.words:FindFirstChildOfClass("UIStroke")
		if line then
			line.Transparency = 1 - k
		end
	end
end

----------------------------------------------------------------------------------------------- flights

local function point(one: Point | CFrame): Point
	if typeof(one) == "CFrame" then
		return { at = one.Position, look = one.Position + one.LookVector * 30 }
	end
	return one :: Point
end

-- Slow at the beginning and the end, even in the middle. Gives the share of the way after the share t of the time.
local function gentle(t: number): number
	local a = 0.22
	local top = 1 / (1 - a)
	if t < a then
		return top * t * t / (2 * a)
	elseif t > 1 - a then
		return 1 - top * (1 - t) * (1 - t) / (2 * a)
	end
	return top * (t - a / 2)
end
CameraMoves.gentle = gentle

function CameraMoves.fly(o: Flight): (whole: boolean) -> ()
	local points: { Point } = {}
	for i, one in o.points do
		points[i] = point(one)
	end
	assert(#points > 0, "CameraMoves.fly needs at least one point: { at = Vector3, look = Vector3 }")
	local places, looks = {}, {}
	for i, one in points do
		places[i], looks[i] = one.at, one.look
	end
	local long = 0
	for i = 2, #places do
		long += (places[i] - places[i - 1]).Magnitude
	end
	local time = math.clamp(o.time or math.max(4, long / 26), 0.5, 40)
	local calm = Comfort.calm
	local began, bars = Clock.real, o.bars ~= false
	local stage = theatre()
	local word = ""
	local wasStill = false
	stage.gui.Enabled = true
	if stage.skip then
		stage.skip.Visible = false
	end
	-- Asks for the parts of the world that lie on the way, so that the flight does not pass through emptiness.
	task.spawn(function()
		for _, one in points do
			pcall(function()
				Players.LocalPlayer:RequestStreamAroundAsync(one.look, 4)
			end)
		end
	end)
	local stop: (whole: boolean) -> ()
	stop = hold(function()
		local t = (Clock.real - began) / time
		if t >= 1 then
			return nil, nil
		end
		local _, human = body()
		local walks = human ~= nil and human.MoveDirection.Magnitude > 0.1
		wasStill = wasStill or not walks -- who still holds a key from before the flight does not skip it by accident
		-- after a second: walking off, a click on Skip or a tap ends the flight
		if o.skip ~= false and Clock.real - began > 1 then
			if stage.skip and not stage.skip.Visible then
				stage.skip.Visible = true
				stage.press = function()
					stop(false)
				end
			end
			if walks and wasStill then
				stop(false)
			end
		end
		local inside = math.clamp(math.min(t * time / 0.5, (1 - t) * time / 0.5), 0, 1)
		if bars then
			stage.top.Size, stage.low.Size = UDim2.fromScale(1, 0.1 * inside), UDim2.fromScale(1, 0.1 * inside)
		end
		local way = if calm then t else gentle(t)
		local index = math.clamp(math.floor(way * (#points - 1) + 0.5) + 1, 1, #points)
		local text = points[index].text or ""
		if text ~= word then
			word = text
			if text ~= "" then
				stage.words.Text = text
			end
		end
		local shown = 1 - stage.words.TextTransparency
		wordsAt(math.clamp(shown + (if word ~= "" and inside >= 1 then 0.06 else -0.08), 0, 1))
		local fov = points[index].fov
		if calm then -- still pictures, a soft cut between them
			local still = math.clamp(math.floor(t * #points) + 1, 1, #points)
			local within = t * #points % 1
			stage.black.BackgroundTransparency = math.clamp(math.min(within, 1 - within) * time / #points / 0.25, 0, 1)
			return CFrame.lookAt(points[still].at, points[still].look), points[still].fov
		end
		return CFrame.lookAt(Sums.way(places, way), Sums.way(looks, way)), fov
	end, function(whole)
		stage.press = nil
		stage.top.Size, stage.low.Size = UDim2.fromScale(1, 0), UDim2.fromScale(1, 0)
		stage.black.BackgroundTransparency = 1
		wordsAt(0)
		stage.gui.Enabled = false
		if o.done then
			o.done(whole)
		end
	end)
	return stop
end

-- The first look at the world: along the marks with the tag View, sorted by their Order. Attribute Tour = false leaves one out.
-- Call it only once per player: remember it in his data, for instance MyData "toured".
function CameraMoves.tour(o: { time: number?, done: ((whole: boolean) -> ())?, most: number? }?): boolean
	local options = o or {} :: any
	local marks = {}
	for _, mark in CollectionService:GetTagged("View") do
		if mark:IsA("PVInstance") and mark:IsDescendantOf(Workspace) and mark:GetAttribute("Tour") ~= false then
			table.insert(marks, mark)
		end
	end
	table.sort(marks, function(a: any, b: any)
		return (a:GetAttribute("Order") or 99) < (b:GetAttribute("Order") or 99)
	end)
	while #marks > (options.most or 5) do
		table.remove(marks)
	end
	if #marks == 0 then
		if options.done then
			task.spawn(options.done, false)
		end
		return false
	end
	local points: { Point | CFrame } = {}
	for i = #marks, 1, -1 do -- the far places first, it ends where the player stands
		local mark = marks[i] :: any
		local place = (mark :: PVInstance):GetPivot()
		table.insert(points, { at = place.Position, look = place.Position + place.LookVector * 40, text = mark:GetAttribute("Text"), fov = nil })
	end
	CameraMoves.fly({ points = points, time = options.time or 3.2 * #points + 1, done = options.done })
	return true
end

----------------------------------------------------------------------------------------------- shop view

local function box(thing: Instance): (CFrame, Vector3)
	if thing:IsA("Model") then
		return thing:GetBoundingBox()
	elseif thing:IsA("BasePart") then
		return thing.CFrame, thing.Size
	end
	local at = (thing :: any) :: Attachment
	return at.WorldCFrame, Vector3.one * 4
end

-- Goes in front of a thing and stays there until back(). front = its LookVector side; shift leaves room for a window beside it.
function CameraMoves.show(target: Instance | CFrame, options: { time: number?, fov: number?, far: number?, shift: number?, height: number? }?)
	local o = options or {} :: any
	local goal: CFrame
	local fov = o.fov or 45
	if typeof(target) == "CFrame" then
		goal = target
	else
		local frame, size = box(target :: Instance)
		local high = math.max(size.Y, size.X * 0.7, 2)
		local far = o.far or (high / 2) / math.tan(math.rad(fov / 2)) * 1.5
		local front = frame.LookVector * Vector3.new(1, 0, 1)
		front = if front.Magnitude < 0.05 then -Vector3.zAxis else front.Unit
		local eye = frame.Position + front * far + Vector3.new(0, high * (o.height or 0.18), 0)
		goal = CFrame.lookAt(eye, frame.Position) * CFrame.new((o.shift or 0) * high, 0, 0)
	end
	local from, wide = camera().CFrame, camera().FieldOfView
	local began, time = Clock.real, if Comfort.calm then 0 else o.time or 0.6
	hold(function()
		if typeof(target) == "Instance" and not target:IsDescendantOf(Workspace) then
			return nil, nil -- sold, gone: home
		end
		local t = if time <= 0 then 1 else math.clamp((Clock.real - began) / time, 0, 1)
		local k = Sums.ease("quintOut", t)
		return from:Lerp(goal, k), wide + (fov - wide) * k
	end)
end

-- Gives the camera back at once, whatever holds it.
function CameraMoves.back()
	if mine then
		mine.stop(true)
	end
end

function CameraMoves.busy(): boolean
	return mine ~= nil
end

----------------------------------------------------------------------------------------------- the boss comes

-- Low and close, then back and up, with its name. 3.5 s, the player may skip it.
function CameraMoves.entrance(boss: Model, options: { name: string?, time: number?, done: ((whole: boolean) -> ())?, effect: string? }?)
	local o = options or {} :: any
	local frame, size = box(boss)
	local front = frame.LookVector * Vector3.new(1, 0, 1)
	front = if front.Magnitude < 0.05 then -Vector3.zAxis else front.Unit
	local side = front:Cross(Vector3.yAxis)
	local high = math.max(size.Y, 6)
	local foot = frame.Position - Vector3.new(0, size.Y / 2, 0)
	local time = o.time or 3.5
	Clock.after(time * 0.3, function()
		Feel.shake(0.55)
		Sounds.play("boom", frame.Position)
		Effects.play(o.effect or "slam", foot, { radius = high, mine = true, sound = false })
	end)
	CameraMoves.fly({
		points = {
			{ at = foot + front * high * 0.9 + side * high * 0.5 + Vector3.new(0, high * 0.18, 0), look = foot + Vector3.new(0, high * 0.75, 0) },
			{ at = foot + front * high * 1.15 + side * high * 0.15 + Vector3.new(0, high * 0.3, 0), look = foot + Vector3.new(0, high * 0.7, 0), text = o.name },
			{ at = foot + front * high * 2 - side * high * 0.5 + Vector3.new(0, high * 0.8, 0), look = foot + Vector3.new(0, high * 0.45, 0), text = o.name },
		},
		time = time, done = o.done,
	})
end

----------------------------------------------------------------------------------------------- other angles for the whole game

-- shoulder: for aiming. top, iso, side: for party, tower defence, jumping games. They follow like the official platformer template:
-- quickly to the side, slowly up and down, never more than 8 studs behind. normal gives everything back.
local ANGLES: { [string]: { pitch: number, turn: number, far: number, fov: number, up: number } } = {
	top = { pitch = 66, turn = 0, far = 46, fov = 50, up = 0 },
	iso = { pitch = 38, turn = 45, far = 150, fov = 16, up = 1 },
	side = { pitch = 9, turn = 0, far = 38, fov = 45, up = 4 },
}
local lockedHuman: { human: Humanoid, link: RBXScriptConnection? }? = nil

local function normal()
	local player = Players.LocalPlayer
	if mine then
		mine.stop(true)
	end
	if plain then
		camera().FieldOfView = plain.fov
		player.CameraMinZoomDistance, player.CameraMaxZoomDistance = plain.least, plain.most
		plain = nil
	end
	player.CameraMode = Enum.CameraMode.Classic
	UserInputService.MouseBehavior = Enum.MouseBehavior.Default
	if lockedHuman then
		if lockedHuman.link then
			lockedHuman.link:Disconnect()
		end
		lockedHuman.human.AutoRotate = true
		lockedHuman.human.CameraOffset = Vector3.zero
		lockedHuman = nil
	end
end

function CameraMoves.view(name: Views, options: { far: number?, pitch: number?, turn: number?, fov: number? }?)
	local player = Players.LocalPlayer
	normal()
	local view = camera()
	if name == "normal" then
		return
	end
	plain = { fov = view.FieldOfView, least = player.CameraMinZoomDistance, most = player.CameraMaxZoomDistance }
	if name == "first" then
		player.CameraMode = Enum.CameraMode.LockFirstPerson
		return
	elseif name == "shoulder" then
		local _, human = body()
		if human then
			human.CameraOffset = Vector3.new(1.9, 0.5, 0)
			human.AutoRotate = false
			player.CameraMinZoomDistance, player.CameraMaxZoomDistance = 9, 9
			lockedHuman = { human = human, link = RunService.PreRender:Connect(function()
				UserInputService.MouseBehavior = Enum.MouseBehavior.LockCenter
				local root = human.RootPart
				local look = camera().CFrame.LookVector * Vector3.new(1, 0, 1)
				if root and look.Magnitude > 0.01 and human.Health > 0 then
					root.CFrame = CFrame.lookAlong(root.Position, look)
				end
			end) }
		end
		return
	end
	local angle = ANGLES[name]
	if not angle then
		error(`There is no view "{name}": normal, shoulder, top, side, iso, first`, 2)
	end
	local o = options or {} :: any
	local turn = CFrame.Angles(0, math.rad(o.turn or angle.turn), 0) * CFrame.Angles(-math.rad(o.pitch or angle.pitch), 0, 0)
	local far, fov = o.far or angle.far, o.fov or angle.fov
	local at: Vector3? = nil
	hold(function(dt)
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart")
		if root and root:IsA("BasePart") then
			local goal = root.Position + Vector3.new(0, angle.up, 0)
			local now = at or goal
			local flat = Vector3.new(goal.X, 0, goal.Z)
			local next = Vector3.new(now.X, 0, now.Z):Lerp(flat, Sums.follow(20, dt)) + Vector3.new(0, Sums.lerp(now.Y, goal.Y, Sums.follow(5, dt)), 0)
			if (next - goal).Magnitude > 8 then
				next = goal + (next - goal).Unit * 8
			end
			at = next
		end
		return (CFrame.new(at or Vector3.zero) * turn) * CFrame.new(0, 0, far), fov
	end, function() end)
end

-- A respawn takes the camera away from top, side and iso: they are laid on again by themselves.
local wanted: { name: Views, options: any }? = nil
do
	local set = CameraMoves.view
	function CameraMoves.view(name: Views, options: any)
		if not wanted then
			Players.LocalPlayer.CharacterAdded:Connect(function(character)
				character:WaitForChild("Humanoid", 10)
				task.wait()
				if wanted and wanted.name ~= "normal" then
					set(wanted.name, wanted.options)
				end
			end)
		end
		wanted = { name = name, options = options }
		set(name, options)
	end
end

----------------------------------------------------------------------------------------------- pictures

local hidden: { [ScreenGui]: boolean } = {}
-- Holds the camera at a place and hides everything of the screen, for icons and thumbnails. CameraMoves.back() ends it.
function CameraMoves.photo(at: Point | CFrame | Instance, fov: number?)
	local gui = Players.LocalPlayer:WaitForChild("PlayerGui")
	for _, layer in gui:GetChildren() do
		if layer:IsA("ScreenGui") and layer.Enabled then
			hidden[layer] = true
			layer.Enabled = false
		end
	end
	local place: CFrame
	if typeof(at) == "Instance" then
		place = (at :: PVInstance):GetPivot()
	elseif typeof(at) == "CFrame" then
		place = at
	else
		local one = at :: Point
		place = CFrame.lookAt(one.at, one.look)
	end
	hold(function()
		return place, fov or 40
	end, function()
		for layer in hidden do
			layer.Enabled = true
		end
		table.clear(hidden)
	end)
end

return CameraMoves

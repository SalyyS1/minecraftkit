--!strict
-- @part guide | shows a new player the next step: one line of words and an arrow to the place, the thing or the button | needs ui
--
--   Guide.to(workspace.World.Buildings.Stall, "Sell your fish")      -- a part, a model, a Vector3 or a button of the screen
--   Guide.to(nil)                                                    -- nothing more to show
-- The first minutes as a list. The server notes each step with Steps.done(player, "cast"), the guide goes on by itself:
--   Guide.start{ follow = "steps", steps = {
--       { id = "cast", text = "Cast your line", icon = "rod", at = function() return Guide.mark("Zone", "Dock") end },
--       { id = "sell", text = "Sell the fish", icon = "coin", at = function() return Guide.mark("Shop") end },
--   } }
-- Without a server behind it: leave `follow` out and call Guide.done("cast").
--
-- One arrow, one verb. The arrow hangs over the place; when the place is out of view, it waits at the edge of the screen and
-- points the way. It never stops the player and never covers the middle. It does not decide when a step is over.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Basic = require("./Interface/Basic")
local Core = require("./Interface/Core")
local Hud = require("./Screens/Hud")

local make = Core.make

local Guide = {}

export type Target = Instance | Vector3
export type Step = { id: string, text: string, icon: string?, at: (() -> Target?)?, of: number? }
export type Plan = {
	steps: { Step },
	follow: string?, -- the field of the save in which the server module Steps notes what is done: "steps"
	from: any?, -- without follow: the id of the last finished step, or a table of finished ones
	saw: ((string) -> ())?,
	finished: (() -> ())?,
}

local sign: BillboardGui? = nil -- over the place
local edge: Frame? = nil -- at the rim of the screen
local ring: Frame? = nil -- around a button
local link: RBXScriptConnection? = nil

local function clear()
	if link then
		link:Disconnect()
		link = nil
	end
	for _, old in { sign :: Instance?, edge :: Instance?, ring :: Instance? } do
		if old then
			old:Destroy()
		end
	end
	sign, edge, ring = nil, nil, nil
end

local function place(target: Target): Vector3?
	if typeof(target) == "Vector3" then
		return target
	end
	local thing = target :: any
	if thing:IsA("Model") then
		local box, size = thing:GetBoundingBox()
		return box.Position + Vector3.new(0, size.Y / 2, 0)
	elseif thing:IsA("BasePart") then
		return thing.Position + Vector3.new(0, thing.Size.Y / 2, 0)
	elseif thing:IsA("Attachment") then
		return thing.WorldPosition
	end
	return nil
end

local function bounce(): number
	return if Core.device.calm then 0 else math.abs(math.sin(os.clock() * 3.4))
end

-- A button of the screen gets a ring that breathes and a hand below it.
local function toButton(button: GuiObject)
	local layer = Core.layer("Notes")
	local frame: Frame = make("Frame", { Name = "Highlight", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Parent = layer }, {
		Core.corner(Core.style.shape.corner), Core.stroke("ink", 6), Core.stroke("new", 4), Core.stroke("ink", 1.5, "Inner"),
	})
	local hand = Basic.icon("hand", 34, "light", "gold")
	hand.AnchorPoint, hand.Parent = Vector2.new(0.5, 0), frame
	ring = frame
	link = RunService.RenderStepped:Connect(function()
		if not button:IsDescendantOf(game) then
			clear()
			return
		end
		local scale, wide = Core.device.scale, bounce() * 6
		local at = (button.AbsolutePosition + button.AbsoluteSize / 2 - layer.AbsolutePosition) / scale
		frame.Position = UDim2.fromOffset(at.X, at.Y)
		frame.Size = UDim2.fromOffset(button.AbsoluteSize.X / scale + 8 + wide, button.AbsoluteSize.Y / scale + 8 + wide)
		frame.Visible = button.Visible
		hand.Position = UDim2.new(0.5, 8, 1, 4 + wide)
	end)
end

local function toPlace(target: Target)
	local up = place(target)
	if not up then
		return
	end
	local anchor = make("Part", { Name = "GuideArrow", Size = Vector3.one * 0.2, Transparency = 1, Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, CFrame = CFrame.new(up), Parent = Workspace })
	local arrow = Basic.icon("down", 44, "gold", "gold")
	arrow.AnchorPoint, arrow.Position = Vector2.new(0.5, 1), UDim2.new(0.5, 0, 1, -16)
	local far = Basic.text("", { name = "Distance", voice = "number", size = "small", color = "light", outline = "ink", align = "center", raw = true })
	far.AnchorPoint, far.Position = Vector2.new(0.5, 1), UDim2.fromScale(0.5, 1)
	local gui: BillboardGui = make("BillboardGui", { Name = "Arrow", Adornee = anchor, AlwaysOnTop = true, Size = UDim2.fromOffset(90, 78), StudsOffsetWorldSpace = Vector3.new(0, 1.5, 0), LightInfluence = 0, Parent = anchor }, {
		make("UIScale", { Scale = Core.device.scale }), arrow, far,
	})
	sign = gui
	local pointer = Basic.icon("arrow", 40, "gold", "gold")
	pointer.AnchorPoint, pointer.Position = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5)
	local rim: Frame = make("Frame", { Name = "OffscreenArrow", AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(54, 54), BackgroundColor3 = "dark", BackgroundTransparency = 0.25, Visible = false, Parent = Core.layer("Notes") }, {
		Core.corner(if Core.style.shape.small <= 3 then Core.style.shape.small else 0.5), Core.stroke("gold", 2.5, "Inner"), pointer,
	})
	edge = rim
	link = RunService.RenderStepped:Connect(function()
		local camera = Workspace.CurrentCamera
		local now = place(target)
		if not camera or not now then
			clear()
			anchor:Destroy()
			return
		end
		anchor.CFrame = CFrame.new(now)
		local character = Players.LocalPlayer.Character
		local distance = if character then (character:GetPivot().Position - now).Magnitude else 0
		far.Text = if distance > 20 then `{math.floor(distance / 5) * 5} studs` else ""
		arrow.Position = UDim2.new(0.5, 0, 1, -16 - bounce() * 12)
		local seen, inView = camera:WorldToViewportPoint(now)
		local view = camera.ViewportSize
		local mid = view / 2
		local away = Vector2.new(seen.X, seen.Y) - mid
		if seen.Z < 0 then
			away = -away -- behind the camera everything is mirrored
			if math.abs(away.Y) < 1 then
				away = Vector2.new(away.X, 1)
			end
		end
		local out = not inView or math.abs(away.X) > mid.X * 0.94 or math.abs(away.Y) > mid.Y * 0.9
		rim.Visible = out
		if out then
			-- on an oval that keeps clear of the top bar and of both thumbs
			local radius = Vector2.new(mid.X * 0.8, mid.Y * 0.62)
			local long = math.sqrt((away.X / radius.X) ^ 2 + (away.Y / radius.Y) ^ 2)
			local at = mid + away / math.max(long, 0.001)
			local layer = Core.layer("Notes")
			local spot = (at - layer.AbsolutePosition - Vector2.new(0, (view.Y - layer.AbsoluteSize.Y))) / Core.device.scale
			rim.Position = UDim2.fromOffset(spot.X, spot.Y)
			pointer.Rotation = math.deg(math.atan2(away.Y, away.X))
		end
	end)
	gui.Destroying:Connect(function()
		anchor:Destroy()
	end)
end

function Guide.to(target: Target?, words: string?, icon: string?, now: number?, of: number?)
	clear()
	Hud.goal(if words then { text = words, icon = icon or "arrow", now = now, of = of } else nil)
	if not target then
		return
	end
	if typeof(target) == "Instance" and target:IsA("GuiObject") then
		toButton(target)
	else
		toPlace(target)
	end
end

--------------------------------------------------------------------------------------------------- the first minutes

local plan: Plan? = nil
local at = 0
local counted = 0
local stop: () -> () = function() end

-- The thing in the world with this tag, the nearest one when there are several: Guide.mark("Shop"), Guide.mark("Zone", "Dock").
-- The name is looked for in the attributes Name and Id.
function Guide.mark(tag: string, name: string?): Instance?
	local character = Players.LocalPlayer.Character
	local from = if character then character:GetPivot().Position else Vector3.zero
	local best, near = nil, math.huge
	for _, one in CollectionService:GetTagged(tag) do
		if one:IsDescendantOf(Workspace) and (not name or one:GetAttribute("Name") == name or one:GetAttribute("Id") == name) then
			local spot = place(one)
			local far = if spot then (spot - from).Magnitude else 1e6
			if far < near then
				best, near = one, far
			end
		end
	end
	return best
end

local function show()
	local p = plan
	local step = p and p.steps[at]
	if not p or not step then
		Guide.to(nil)
		if p and p.finished then
			p.finished()
		end
		plan = nil
		return
	end
	local target = step.at and step.at()
	Guide.to(target :: any, step.text, step.icon, counted, step.of)
	if step.at and not target then -- the place has not arrived yet: try again until it has
		local mine = step
		task.delay(0.5, function()
			if plan == p and p.steps[at] == mine then
				show()
			end
		end)
	end
end

-- The place of the first step that is not done yet.
local function due(steps: { Step }, done: any): number
	if type(done) == "table" then
		for i, step in steps do
			if not done[step.id] then
				return i
			end
		end
		return #steps + 1
	end
	for i, step in steps do
		if step.id == done then
			return i + 1
		end
	end
	return 1
end

-- An old player never sees the start again: he goes on where he was.
function Guide.start(new: Plan)
	stop()
	stop = function() end
	if not new.follow then
		plan, at, counted = new, due(new.steps, new.from), 0
		show()
		return
	end
	local known = false
	stop = Core.follow(new.follow, function(done: any)
		local now = due(new.steps, done or {})
		if not known then
			known = true
			plan, at, counted = new, now, 0
			show()
		elseif plan == new and now > at then
			Core.sound("reward")
			if new.saw then
				new.saw(new.steps[now - 1].id)
			end
			at, counted = now, 0
			show()
		end
	end)
end

-- Tell it when something happened. Steps that are not the current one are ignored, so it may be called every time.
function Guide.done(id: string)
	local p = plan
	local step = p and p.steps[at]
	if not p or not step or step.id ~= id then
		return
	end
	counted += 1
	if step.of and counted < step.of then
		Hud.goal({ text = step.text, icon = step.icon, now = counted, of = step.of })
		return
	end
	Core.sound("reward")
	if p.saw then
		p.saw(id)
	end
	at += 1
	counted = 0
	show()
end

function Guide.step(): string?
	local step = plan and plan.steps[at]
	return if step then step.id else nil
end

return Guide

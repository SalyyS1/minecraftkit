--!strict
-- Hands, feet and head of ONE player: walks with real physics, turns the camera, presses buttons and keys.
--	local body = Body.new(player, Context, { phone = false })
--	body:go(place, { near = 4, seconds = 8 })        "" when it arrived, else the reason: "blocked", "time", "window" ...
--	body:press(button)   body:key("E")   body:hold(prompt)   body:jump()
-- It knows places because feet must know them. It never tells them to the mind.
local ContextActionService = game:GetService("ContextActionService")
local PathfindingService = game:GetService("PathfindingService")
local RunService = game:GetService("RunService")
local StarterPlayer = game:GetService("StarterPlayer")
local UserInputService = game:GetService("UserInputService")

local Body = {}
Body.__index = Body

function Body.new(player: Player, context: any, settings: { [string]: any }): any
	local self: any = setmetatable({}, Body)
	self.player, self.context, self.settings = player, context, settings
	self.yaw, self.pitch, self.zoom = 0, math.rad(if settings.phone then -18 else -14), 12.5
	self.heading, self.goalYaw = nil :: Vector3?, nil :: number?
	self.last = Vector3.new(0, 10, 0)
	self.stop = nil :: (() -> string?)?
	-- An input object cannot be made. One that the engine hands out can be filled in.
	ContextActionService:BindAction("RbxPlayInput", function(_, _, input: InputObject)
		self.input = self.input or input
		return Enum.ContextActionResult.Pass
	end, false, Enum.KeyCode.F15)
	ContextActionService:UnbindAction("RbxPlayInput")
	RunService.RenderStepped:Connect(function(dt)
		self:frame(dt)
	end)
	return self
end

function Body:root(): BasePart?
	local character = self.player.Character
	return character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
end

function Body:human(): Humanoid?
	local character = self.player.Character
	return character and character:FindFirstChildOfClass("Humanoid")
end

function Body:position(): Vector3
	local root = self:root()
	if root then
		self.last = root.Position
	end
	return self.last
end

function Body:alive(): boolean
	local human = self:human()
	return human ~= nil and human.Health > 0 and self:root() ~= nil
end

local function turnBy(from: number, to: number, most: number): number
	local gap = (to - from + math.pi) % (2 * math.pi) - math.pi
	return from + math.clamp(gap, -most, most)
end

-- What Roblox's own player scripts do for a real player: thumb to feet, and a camera behind the head.
function Body:frame(dt: number)
	local root, human = self:root(), self:human()
	if not root or not human then
		return
	end
	if self.known ~= root then
		self.known = root
		-- the platform gives every new body the speed and the jump of StarterPlayer
		if human.WalkSpeed == 16 then
			human.WalkSpeed = StarterPlayer.CharacterWalkSpeed
		end
		if human.JumpHeight == 7.2 then
			human.JumpHeight = StarterPlayer.CharacterJumpHeight
		end
		local look = root.CFrame.LookVector
		self.yaw = math.atan2(-look.X, -look.Z)
	end
	human:Move(self.heading or Vector3.zero, false)
	if self.goalYaw then
		self.yaw = turnBy(self.yaw, self.goalYaw, math.rad(220) * dt)
	end
	local camera = workspace.CurrentCamera
	self.ownCamera = camera.CameraType == Enum.CameraType.Custom
	if not self.ownCamera then
		return -- the game moves the camera itself
	end
	local head = root.Position + Vector3.new(0, 1.5, 0)
	local first = self.player.CameraMode == Enum.CameraMode.LockFirstPerson
	local zoom = if first then 0.1 else math.clamp(self.zoom, StarterPlayer.CameraMinZoomDistance, math.max(0.5, StarterPlayer.CameraMaxZoomDistance))
	local turn = CFrame.fromEulerAnglesYXZ(self.pitch, self.yaw, 0)
	local back = -turn.LookVector * zoom
	if not first then
		local rule = RaycastParams.new()
		rule.FilterType, rule.FilterDescendantsInstances, rule.RespectCanCollide = Enum.RaycastFilterType.Exclude, { self.player.Character }, true
		local hit = workspace:Raycast(head, back, rule)
		if hit and hit.Instance.Transparency < 0.5 then
			back = back.Unit * math.max(0.6, hit.Distance - 0.4)
		end
	end
	camera.CFrame = CFrame.new(head + back) * turn
	camera.Focus = CFrame.new(head)
end

function Body:face(place: Vector3)
	local offset = place - self:position()
	if offset.X ~= 0 or offset.Z ~= 0 then
		self.goalYaw = math.atan2(-offset.X, -offset.Z)
	end
end

function Body:turn(degrees: number)
	self.goalYaw = (self.goalYaw or self.yaw) - math.rad(degrees)
	local clock = 0
	while clock < 1.2 and self.goalYaw and math.abs((self.goalYaw - self.yaw + math.pi) % (2 * math.pi) - math.pi) > 0.03 do
		clock += task.wait()
	end
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

function Body:route(target: Vector3): { PathWaypoint }?
	local path = PathfindingService:CreatePath({ AgentRadius = 2, AgentHeight = 5, AgentCanJump = true, AgentCanClimb = true, WaypointSpacing = 7, Costs = { Salt = 9, Water = 9 } })
	local ok = pcall(function()
		path:ComputeAsync(self:position(), target)
	end)
	if ok and path.Status == Enum.PathStatus.Success then
		return path:GetWaypoints()
	end
	return nil
end

export type Walk = { near: number?, seconds: number?, straight: boolean?, target: Instance? }

-- Walks to a place. The reasons to stop early: "blocked", "time", "dead", or whatever self.stop() says ("window", "hurt" ...).
function Body:go(target: Vector3, options: Walk?): string
	local o: Walk = options or {}
	local near, left = o.near or 2.5, o.seconds or 10
	local points: { any } = {}
	if not o.straight and flat(target - self:position()).Magnitude > 6 then
		points = self:route(target) or {}
	end
	self.straight, self.goal = #points == 0, target
	local at, stuck, tries, mark = 2, 0, 0, self:position()
	local best, bestAt, idle = math.huge, 0, 0 -- how close he has come; sliding along a wall is no progress
	local why = "time"
	while left > 0 do
		if not self:alive() then
			why = "dead"
			break
		end
		local here = self:position()
		if flat(target - here).Magnitude <= near and math.abs(target.Y - here.Y) < 14 then
			why = ""
			break
		end
		local point = points[at]
		while point and flat(point.Position - here).Magnitude < 2 do
			at += 1
			point = points[at]
		end
		local toward = flat((if point then point.Position else target) - here)
		if point and point.Action == Enum.PathWaypointAction.Jump and toward.Magnitude < 5 then
			(self:human() :: Humanoid).Jump = true
		end
		if toward.Magnitude < 0.3 then
			why = if flat(target - here).Magnitude <= near + 3 and math.abs(target.Y - here.Y) < 14 then "" else "blocked"
			break
		end
		if at ~= bestAt or toward.Magnitude < best - 1 then
			best, bestAt, idle = toward.Magnitude, at, 0
		elseif idle > 2.4 then
			why = "blocked"
			break
		end
		self.heading = toward.Unit
		self.goalYaw = math.atan2(-toward.X, -toward.Z)
		local dt = task.wait()
		left -= dt
		stuck += dt
		idle += dt
		-- jumping on the spot is no way forward; standing on something higher is
		local human = self:human()
		if flat(self:position() - mark).Magnitude > 1.2 or (math.abs(self:position().Y - mark.Y) > 1.2 and human and human.FloorMaterial ~= Enum.Material.Air) then
			mark, stuck, tries = self:position(), 0, 0
		elseif stuck > 0.35 then
			stuck = 0
			tries += 1
			if tries >= 6 then
				why = "blocked"
				break
			end
			(self:human() :: Humanoid).Jump = true
		end
		local halt = self.stop and self.stop()
		if halt then
			why = halt
			break
		end
	end
	self.heading = nil
	return why
end

function Body:jump()
	local human = self:human()
	if human then
		human.Jump = true
	end
end

function Body:hold(prompt: ProximityPrompt)
	prompt:InputHoldBegin()
	task.wait(prompt.HoldDuration + 0.08)
	prompt:InputHoldEnd()
end

local function actions(where: { Instance }, test: (any) -> boolean): { any }
	local found = {}
	for _, root in where do
		for _, item in root:GetDescendants() do
			if item:IsA("InputBinding") and test(item) and item.Parent and item.Parent:IsA("InputAction") then
				table.insert(found, item.Parent)
			end
		end
	end
	return found
end

local function pushAndLet(list: { any }, seconds: number)
	for _, action in list do
		pcall(function()
			if action.Type == Enum.InputActionType.Bool then
				action:Fire(true)
			end
		end)
	end
	task.wait(seconds)
	for _, action in list do
		pcall(function()
			if action.Type == Enum.InputActionType.Bool then
				action:Fire(false)
			end
		end)
	end
end

function Body:give(name: string, keyCode: Enum.KeyCode, kind: Enum.UserInputType, state: Enum.UserInputState, place: Vector3?)
	local input: any = self.input
	if input then
		input.KeyCode, input.UserInputType, input.UserInputState = keyCode, kind, state
		input.Position = place or Vector3.zero
		self.context.FireEvent(UserInputService, name, input, false)
	end
end

-- Presses a button of the screen as a finger or the mouse does: down, up, click, and every input action that hangs on it.
function Body:press(button: GuiButton)
	local middle = button.AbsolutePosition + button.AbsoluteSize / 2
	local fire, place = self.context.FireEvent, Vector3.new(middle.X, middle.Y, 0)
	local hung = actions({ self.player.PlayerGui, game:GetService("ReplicatedStorage"), self.player }, function(binding)
		return binding.UIButton == button
	end)
	local input: any = self.input
	if input then
		input.KeyCode, input.UserInputType = Enum.KeyCode.None, if self.settings.phone then Enum.UserInputType.Touch else Enum.UserInputType.MouseButton1
		input.UserInputState, input.Position = Enum.UserInputState.Begin, place
		fire(button, "InputBegan", input)
	end
	if not self.settings.phone then
		fire(button, "MouseEnter", middle.X, middle.Y)
	end
	fire(button, "MouseButton1Down", middle.X, middle.Y)
	pushAndLet(hung, 0.07)
	if input then
		input.UserInputState = Enum.UserInputState.End
		fire(button, "InputEnded", input)
	end
	fire(button, "MouseButton1Up", middle.X, middle.Y)
	fire(button, "MouseButton1Click")
	fire(button, "Activated", input, 1)
	if not self.settings.phone then
		fire(button, "MouseLeave", middle.X, middle.Y)
	end
end

-- A key of the keyboard: the game may listen with input actions or with UserInputService.
function Body:key(name: string, seconds: number?)
	local code = (Enum.KeyCode :: any)[name]
	local hung = actions({ self.player.PlayerGui, game:GetService("ReplicatedStorage"), self.player, workspace }, function(binding)
		return binding.KeyCode == code
	end)
	self:give("InputBegan", code, Enum.UserInputType.Keyboard, Enum.UserInputState.Begin)
	pushAndLet(hung, seconds or 0.1)
	self:give("InputEnded", code, Enum.UserInputType.Keyboard, Enum.UserInputState.End)
end

-- The left mouse button or a tap on the world: tools and own attacks of the game.
function Body:click(seconds: number?)
	local character = self.player.Character
	local tool = character and character:FindFirstChildOfClass("Tool")
	local kind = if self.settings.phone then Enum.UserInputType.Touch else Enum.UserInputType.MouseButton1
	local view = workspace.CurrentCamera.ViewportSize
	local middle = Vector3.new(view.X / 2, view.Y / 2, 0)
	local hung = actions({ self.player.PlayerGui, game:GetService("ReplicatedStorage"), self.player, workspace }, function(binding)
		return binding.KeyCode == Enum.KeyCode.MouseLeftButton
	end)
	self:give("InputBegan", Enum.KeyCode.None, kind, Enum.UserInputState.Begin, middle)
	if tool then
		tool:Activate()
	end
	pushAndLet(hung, seconds or 0.1)
	self:give("InputEnded", Enum.KeyCode.None, kind, Enum.UserInputState.End, middle)
	if tool then
		tool:Deactivate()
	end
end

function Body:write(box: TextBox, words: string)
	local fire = self.context.FireEvent
	fire(box, "Focused")
	box.Text = words
	task.wait(0.05)
	fire(box, "FocusLost", true, self.input)
end

return Body

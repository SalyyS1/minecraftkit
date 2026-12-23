--!strict
-- @part aim | what a device sends for a shot, and the spread both sides compute alike | needs season
-- The device shows the shot at once (sound, recoil, trace) and never waits for the server; the server decides whom it hit.
--
--	local shots = 0                                                          -- in a controller of the game
--	local function shoot()
--		shots += 1
--		local direction = Aim.direction()
--		Messages.shoot:send(shots, direction, workspace:GetServerTimeNow())
--		for _, way in Aim.spread(direction, rifle.spread, rifle.pellets, shots) do trace(way) end
--	end
--
-- The line goes from the own head to the point under the crosshair, because the camera hangs behind the shoulder. So the
-- server, which only knows the head, gets the same line. What it does not do: count ammunition or say who was hit.
local Players = game:GetService("Players")
local Season = require("./Season")

local Aim = {}

local FAR = 1000

-- `screen`: a place on the screen in pixels, for a finger or a free mouse. Missing: the middle.
function Aim.direction(screen: Vector2?): Vector3
	local camera, character = workspace.CurrentCamera, Players.LocalPlayer.Character
	local head = character and character:FindFirstChild("Head")
	local at = screen or camera.ViewportSize / 2
	local ray = camera:ViewportPointToRay(at.X, at.Y)
	if not head or not head:IsA("BasePart") then
		return ray.Direction.Unit
	end
	local rule = RaycastParams.new()
	rule.FilterType = Enum.RaycastFilterType.Exclude
	rule.FilterDescendantsInstances = { character :: Instance }
	local found = workspace:Raycast(ray.Origin, ray.Direction * FAR, rule)
	local eye = head.CFrame.Position
	local to = (if found then found.Position else ray.Origin + ray.Direction * FAR) - eye
	-- a wall between camera and head would turn the shot backwards
	return if to.Magnitude > 1 and to:Dot(ray.Direction) > 0 then to.Unit else ray.Direction.Unit
end

-- One direction for every pellet, inside a cone of `degrees` around the middle. The same number gives the same cone.
function Aim.spread(direction: Vector3, degrees: number?, pellets: number?, number: number): { Vector3 }
	local list = {}
	local side = if math.abs(direction.Y) < 0.99 then direction:Cross(Vector3.yAxis).Unit else Vector3.xAxis
	local up = side:Cross(direction)
	for index = 1, pellets or 1 do
		local out = math.tan(math.rad(degrees or 0)) * math.sqrt(Season.dice(number, index * 2))
		local turn = 2 * math.pi * Season.dice(number, index * 2 + 1)
		table.insert(list, (direction + side * (math.cos(turn) * out) + up * (math.sin(turn) * out)).Unit)
	end
	return list
end

return Aim

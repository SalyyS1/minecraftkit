--!strict
-- @part movers | platforms that move by the shared clock, conveyors and bounce pads, from tags alone; nothing is sent | needs
-- Start it on the devices (Main.client.luau) and on the server: Movers.start(). Then place parts with a tag:
--
--	Mover      attributes To (Vector3: how far and where to), Time (seconds for one way), Wait (seconds at each end)
--	Conveyor   attribute Speed (studs per second, along the front of the part)
--	Bounce     attribute Power (studs per second upwards)
--
-- Every device computes the place of a platform from workspace:GetServerTimeNow(). So all see the same, it never stutters,
-- and a hundred of them cost no traffic. Mover parts stay anchored. Whoever stands on one is carried along.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

type Mover = { part: BasePart, home: CFrame, to: Vector3, time: number, wait: number }

local Movers = {}
local movers: { [Instance]: Mover } = {}

-- 0 at home, 1 at the far end; slow at both ends. Pure, so a test can ask for any moment.
function Movers.share(now: number, way: number, wait: number): number
	local turn = (now % (2 * (way + wait))) / (way + wait)
	local along = math.clamp((turn % 1) * (way + wait) / way, 0, 1)
	local smooth = along * along * (3 - 2 * along)
	return if turn < 1 then smooth else 1 - smooth
end

local function step(now: number, dt: number)
	for _, mover in movers do
		local place = mover.home + mover.to * Movers.share(now, mover.time, mover.wait)
		local before = mover.part.Position
		mover.part.CFrame = place
		-- an anchored part with a speed carries what stands on it
		mover.part.AssemblyLinearVelocity = if dt > 0 then (place.Position - before) / dt else Vector3.zero
	end
end

local function each(tag: string, add: (part: BasePart) -> (), remove: ((part: Instance) -> ())?)
	local function try(part: Instance)
		if part:IsA("BasePart") then
			add(part)
		end
	end
	for _, part in CollectionService:GetTagged(tag) do
		try(part)
	end
	CollectionService:GetInstanceAddedSignal(tag):Connect(try)
	if remove then
		CollectionService:GetInstanceRemovedSignal(tag):Connect(remove)
	end
end

function Movers.start()
	each("Mover", function(part)
		local to = part:GetAttribute("To")
		if typeof(to) == "Vector3" and not movers[part] then
			local home = part:GetAttribute("Home") -- a platform that streams in again is not at home any more
			local start: CFrame = if typeof(home) == "CFrame" then home else part.CFrame
			part:SetAttribute("Home", start)
			movers[part] = { part = part, home = start, to = to, time = part:GetAttribute("Time") :: number? or 3, wait = part:GetAttribute("Wait") :: number? or 0.5 }
		end
	end, function(part)
		movers[part] = nil
	end)
	RunService.PreSimulation:Connect(function(dt)
		step(workspace:GetServerTimeNow(), dt)
	end)
	if RunService:IsServer() then
		each("Conveyor", function(part)
			part.AssemblyLinearVelocity = part.CFrame.LookVector * (part:GetAttribute("Speed") :: number? or 10)
		end)
		return
	end
	-- a figure belongs to the device of its player, so the push must happen there
	each("Bounce", function(part)
		part.Touched:Connect(function(hit)
			local character = Players.LocalPlayer.Character
			local root = character and character:FindFirstChild("HumanoidRootPart")
			if character and root and root:IsA("BasePart") and hit:IsDescendantOf(character) and root.AssemblyLinearVelocity.Y < 20 then
				local speed = root.AssemblyLinearVelocity
				root.AssemblyLinearVelocity = Vector3.new(speed.X, part:GetAttribute("Power") :: number? or 90, speed.Z)
			end
		end)
	end)
end

return Movers

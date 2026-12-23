--!strict
-- @part walker | lets a figure with a Humanoid find its way: round walls, up stairs, over gaps, and it never waits for ever | needs
-- For up to about 30 figures: bots, shopkeepers, a monster in a house. For hundreds in the open take Crowd.
--
--	local walker = Walker.new(model)                         -- the model stands in the Workspace, with Humanoid and HumanoidRootPart
--	if walker:goAsync(door.CFrame.Position) then ... end      -- true at the goal; false: no way there, or stopped, or gone
--	walker:follow(function() return Touch.where(player) end)  -- keeps coming; nil from the function: it stands still
--	walker:stop()
--
-- Humanoid.MoveTo alone gives up after 8 seconds and walks against walls. Here every piece of the way has its own time, a
-- figure that hangs somewhere jumps once and then looks for another way, and after three tries it says no.
local PathfindingService = game:GetService("PathfindingService")

export type Walker = {
	model: Model,
	goAsync: (self: Walker, goal: Vector3) -> boolean,
	follow: (self: Walker, goal: () -> Vector3?) -> (),
	stop: (self: Walker) -> (),
}

local NEAR = 2.5 -- studs: close enough to a point of the way
local Walker = {}
local asked, askedAt = 0, 0 -- ways computed in this second, for all figures together
local MOST = 20

local function flat(a: Vector3, b: Vector3): number
	return ((a - b) * Vector3.new(1, 0, 1)).Magnitude
end

function Walker.new(model: Model): Walker
	local humanoid, root = model:FindFirstChildOfClass("Humanoid"), model:FindFirstChild("HumanoidRootPart")
	if not humanoid or not root or not root:IsA("BasePart") then
		error(`{model.Name} needs a Humanoid and a HumanoidRootPart to walk`, 2)
	end
	for _, part in model:GetDescendants() do
		if part:IsA("BasePart") and part:IsDescendantOf(workspace) and not part.Anchored then
			part:SetNetworkOwner(nil) -- or the device of the nearest player moves it, wherever it likes
		end
	end
	local rule = RaycastParams.new()
	rule.FilterType = Enum.RaycastFilterType.Exclude
	rule.FilterDescendantsInstances = { model }
	rule.RespectCanCollide = true
	local self = { model = model } :: Walker
	local order = 0 -- a new order ends the one before

	local function here(): Vector3
		return root.CFrame.Position
	end
	local function lives(mine: number): boolean
		return mine == order and humanoid.Health > 0 and root:IsDescendantOf(workspace)
	end

	-- Free sight over nearly even ground needs no computed way.
	local function open(goal: Vector3): boolean
		local from = here()
		if flat(from, goal) > 60 or math.abs(from.Y - goal.Y) > 5 then
			return false
		end
		local found = workspace:Raycast(from - Vector3.new(0, 1, 0), (goal - from) * Vector3.new(1, 0, 1), rule)
		return found == nil or flat(found.Position, goal) < 3 -- the figure it follows is no wall
	end

	local function way(goal: Vector3): { { place: Vector3, jump: boolean } }?
		if open(goal) then
			return { { place = goal, jump = false } }
		end
		if os.clock() - askedAt > 1 then
			asked, askedAt = 0, os.clock()
		end
		asked += 1
		if asked > MOST then
			task.wait(0.5 + math.random()) -- many at once: the later ones wait a moment
		end
		local path = PathfindingService:CreatePath({ AgentRadius = 2, AgentHeight = 5, AgentCanJump = true, WaypointSpacing = 6 })
		local ok = pcall(function()
			path:ComputeAsync(here(), goal)
		end)
		if not ok or path.Status ~= Enum.PathStatus.Success then
			return nil
		end
		local list = {}
		for _, point: any in path:GetWaypoints() do
			table.insert(list, { place = point.Position, jump = point.Action == Enum.PathWaypointAction.Jump })
		end
		return list
	end

	-- One piece of the way. false when it did not get there in time.
	local function pieceAsync(place: Vector3, jump: boolean, mine: number): boolean
		if jump then
			humanoid.Jump = true
		end
		local began = os.clock()
		local time = flat(here(), place) / math.max(1, humanoid.WalkSpeed) * 1.5 + 1
		local again = 0
		while lives(mine) do
			if flat(here(), place) < NEAR then
				return true
			elseif os.clock() - began > time then
				return false
			end
			if os.clock() >= again then
				again = os.clock() + 4
				humanoid:MoveTo(place)
			end
			task.wait(0.05)
		end
		return false
	end

	local function goAsync(goal: Vector3, mine: number): boolean
		for _ = 1, 3 do
			local points = way(goal)
			if not points or not lives(mine) then
				return false
			end
			local fine = true
			for _, point in points do
				if not pieceAsync(point.place, point.jump, mine) then
					fine = false
					break
				end
			end
			if fine or not lives(mine) then
				return fine
			end
			humanoid.Jump = true
			task.wait(0.3)
		end
		return false
	end

	function self:goAsync(goal)
		order += 1
		return goAsync(goal, order)
	end

	function self:follow(where)
		order += 1
		local mine = order
		task.spawn(function()
			while lives(mine) do
				local goal = where()
				if not goal then
					humanoid:MoveTo(here())
					task.wait(0.5)
				elseif flat(here(), goal) < NEAR * 1.6 then
					task.wait(0.2)
				elseif open(goal) then
					humanoid:MoveTo(goal)
					task.wait(0.2)
				else
					local points = way(goal)
					for index = 1, if points then math.min(4, #points) else 0 do -- then the goal is somewhere else already
						local point = (points :: { any })[index]
						if not lives(mine) or not pieceAsync(point.place, point.jump, mine) then
							break
						end
					end
					task.wait(if points then 0.1 else 1)
				end
			end
		end)
	end

	function self:stop()
		order += 1
		if humanoid.Health > 0 then
			humanoid:MoveTo(here())
		end
	end
	return self
end

return Walker

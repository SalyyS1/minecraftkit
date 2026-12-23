--!strict
-- @part legs | moves enemies that are only numbers: over the ground, round walls, never off a cliff, not into each other | needs grid
-- Crowd uses it. An enemy here is a table with place, look, velocity and turn; nothing of it stands in the Workspace.
--
--	local legs = Legs.new({ ground = function(x, z, y) return Plan.height(x, z) end })       -- best: a height function
--	legs:move(one, goal, speed, width, dt)          -- one step towards the goal; false when it could not go on
--	legs:sees(from, to)                              -- no wall between; nil when this step has no rays left: ask again later
--	legs:begin()                                     -- at the beginning of every step: fresh rays
--
-- Without `ground` a ray is sent down every two studs of way. Rays are counted, so a thousand enemies cannot stop a server;
-- who gets none keeps its height and its opinion until the next step. In narrow mazes use full figures with Walker instead.
local Players = game:GetService("Players")
local Grid = require("@game/ReplicatedStorage/Kit/Grid")

export type One = { place: Vector3, look: number, velocity: Vector3, turn: number, [any]: any }
export type Options = {
	ground: ((x: number, z: number, y: number) -> number?)?, -- height of the ground; nil: there is none, nobody goes there
	ignore: { Instance }?, -- what no ray shall see
}
export type Legs = {
	grid: Grid.Grid,
	begin: (self: Legs) -> (),
	sees: (self: Legs, from: Vector3, to: Vector3) -> boolean?,
	height: (self: Legs, x: number, z: number, y: number) -> number?,
	ahead: (self: Legs, one: One, goal: Vector3, far: number) -> (),
	move: (self: Legs, one: One, goal: Vector3, speed: number, width: number, dt: number) -> boolean,
}

local LOOKS = 50 -- rays per step for seeing and for walls, for all together
local STEPS = 150 -- rays per step downwards
local UP, DOWN = 4, 12 -- studs it climbs and drops in one go
local SIDES = { 0.8, 1.6, 2.4 } -- radians, tried one after the other when a wall is ahead

local Legs = {}

function Legs.new(options: Options?): Legs
	local given: Options = options or {}
	local self = { grid = Grid.new(24) } :: Legs
	local looks, steps = 0, 0
	local rule = RaycastParams.new()
	rule.FilterType = Enum.RaycastFilterType.Exclude

	function self:begin()
		looks, steps = LOOKS, STEPS
		local figures = table.clone(given.ignore or {})
		for _, player in Players:GetPlayers() do
			if player.Character then
				table.insert(figures, player.Character)
			end
		end
		rule.FilterDescendantsInstances = figures
	end

	function self:sees(from, to)
		if looks <= 0 then
			return nil
		end
		looks -= 1
		rule.RespectCanCollide = true
		return workspace:Raycast(from, to - from, rule) == nil
	end

	-- nil: no ground, water, or nobody knows right now.
	function self:height(x, z, y)
		if given.ground then
			return given.ground(x, z, y)
		elseif steps <= 0 then
			return y
		end
		steps -= 1
		rule.RespectCanCollide = true
		local found = workspace:Raycast(Vector3.new(x, y + UP + 1, z), Vector3.new(0, -(UP + DOWN + 2), 0), rule)
		return if found and found.Material ~= Enum.Material.Water then found.Position.Y else nil
	end

	-- Looks along the way it wants to go and remembers a side when a wall is there. Asked while thinking, not at every step.
	function self:ahead(one, goal, far)
		local way = (goal - one.place) * Vector3.new(1, 0, 1)
		one.turn = 0
		if way.Magnitude < 1 then
			return
		end
		local eye = one.place + Vector3.new(0, 2.5, 0)
		local step = way.Unit * math.min(far, way.Magnitude)
		if self:sees(eye, eye + step) ~= false then
			return
		end
		-- always the same way round first, or it would run to and fro in front of a long wall
		local lean = one.lean or (if math.random() < 0.5 then 1 else -1)
		for _, hand in { lean, -lean } do
			for _, side in SIDES do
				if self:sees(eye, eye + CFrame.Angles(0, side * hand, 0) * step) then
					one.turn, one.lean = side * hand, hand
					return
				end
			end
		end
		one.turn = math.pi
	end

	function self:move(one, goal, speed, width, dt)
		local way = (goal - one.place) * Vector3.new(1, 0, 1)
		local far = way.Magnitude
		if far < 0.05 then
			one.velocity = Vector3.zero
			return true
		end
		local along = CFrame.Angles(0, one.turn, 0) * way.Unit
		-- neighbours push each other apart, so a crowd is a crowd and not one enemy with many shadows
		local push, x, z = Vector3.zero, one.place.X, one.place.Z
		for _, other in self.grid:near(x, z, width) do
			if other ~= one then
				local away = (one.place - other.place) * Vector3.new(1, 0, 1)
				local near = away.Magnitude
				push += if near > 0.01 then away / near * (1 - near / width) else Vector3.new(math.random() - 0.5, 0, math.random() - 0.5)
			end
		end
		local step = along + push * 0.8
		step = if step.Magnitude > 1 then step.Unit else step
		local length = math.min(speed * dt, far)
		local to = one.place + step * length
		one.look = math.atan2(-along.X, -along.Z)
		-- the ground is asked every two studs, in between the last answer counts
		one.walked = (one.walked or 2) + length
		local y = one.place.Y
		if one.walked >= 2 or given.ground then
			local ground = self:height(to.X, to.Z, y)
			if not ground or ground > y + UP or ground < y - DOWN then
				one.velocity = Vector3.zero
				one.turn += 0.8 * (one.lean or 1)
				return false
			end
			one.walked, y = 0, ground
		end
		local new = Vector3.new(to.X, y, to.Z)
		one.velocity = (new - one.place) / dt
		one.place = new
		self.grid:put(one, to.X, to.Z)
		return true
	end
	return self
end

return Legs

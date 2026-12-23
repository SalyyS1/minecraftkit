--!strict
-- @part crowd | up to 300 enemies near players at once: numbers on the server, bodies only on the devices | needs brain, crowdwire, damage, hittest, legs, states, values
--
--	Crowd.start(ENEMIES, {                                               -- Shared/Content/Enemies.luau, both sides read it
--		defeated = function(one, by) if by then Wallet.earn(by, "coins", 3, "Gameplay", one.kind) end end,
--		mayAttack = function(player) return not Zones.isIn(player, "safe") end,
--		ground = Plan.height,                                             -- optional, see Legs
--	})
--	local one = Crowd.add("slime", Vector3.new(40, 8, -12))              -- one.id, .place, .life, .state, .data for your own notes
--	Crowd.hurt(one.id, 10, player, "sword")     Crowd.near(place, 30)     Crowd.remove(one.id)     Crowd.clear()
--	Crowd.pace(one.id, 0, 1.2)                                            -- it sits for 1.2 s; 0.5 slower, 1.6 faster; never added up
--
--	ENEMIES = { slime = { life = 30, harm = 8, size = Vector3.new(3, 3, 3), speed = 11, sight = 60, angle = 200, react = 0.5,
--		reach = 5, windup = 0.5, every = 1.4, leash = 120, stroll = 12 } }                       -- the last nine: see Brain
--
-- The device draws them with Bodies.start (same table). It never tells where an enemy is or that it was hit: blows go
-- through Combat with enemies = { Crowd }. For fewer than 30 enemies that must climb and open doors use figures with Walker.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Brain = require("@game/ReplicatedStorage/Kit/Brain")
local CrowdWire = require("@game/ReplicatedStorage/Kit/CrowdWire")
local States = require("@game/ReplicatedStorage/Kit/States")
local Values = require("@game/ReplicatedStorage/Kit/Values")
local Damage = require("./Damage")
local HitTest = require("./HitTest")
local Legs = require("./Legs")

export type Kind = Brain.Kind & { life: number, harm: number, size: Vector3, weight: number? }
export type One = {
	id: number, kind: string, place: Vector3, look: number, velocity: Vector3, turn: number,
	life: number, most: number, state: Brain.State, mind: Brain.Mind, home: Vector3, goal: Vector3?,
	thinkAt: number, downAt: number, sums: { [Player]: number }, data: { [string]: any }, owner: any, [string]: any,
}
export type Options = Legs.Options & {
	defeated: ((one: One, by: Player?) -> ())?,
	struck: ((one: One, player: Player) -> ())?, -- instead of the harm of the table
	mayAttack: ((player: Player) -> boolean)?,
	most: number?, -- enemies on this server, 300 when missing
}

local STEP = 0.1
local SEEN = 150 -- studs: farther away nobody gets them drawn
local CLOSE = 75 -- beyond that half as many messages

local Crowd = {}
Crowd.list = "crowd"
local states = States.new()
local kinds: { [string]: Kind } = {}
local options: Options = {}
local legs: Legs.Legs
local list: { [number]: One } = {}
local many, lastId, turn = 0, 0, 0
local wire: any, lines: any = nil, nil

local function flat(v: Vector3): number
	return math.sqrt(v.X * v.X + v.Z * v.Z)
end

-- Players an enemy may attack in this step, with their places.
local function prey(): { { player: Player, place: Vector3 } }
	local found, may = {}, options.mayAttack
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if character and humanoid and humanoid.Health > 0 and Damage.may(player, nil) and (not may or may(player)) then
			table.insert(found, { player = player, place = character:GetPivot().Position })
		end
	end
	return found
end

-- Nearest first, then the angle, then one ray: the cheap questions come before the dear one.
local function look(one: One, kind: Kind, all: { { player: Player, place: Vector3 } }): Brain.See?
	local target, far, place = nil :: Player?, math.huge, Vector3.zero
	for _, entry in all do
		local distance = flat(entry.place - one.place)
		-- it stays with the one it follows unless another is clearly nearer
		if distance < far * (if entry.player == one.mind.target then 1.3 else 1) then
			target, far, place = entry.player, distance, entry.place
		end
	end
	local sees = false
	if target and far <= kind.sight * 1.5 and math.abs(place.Y - one.place.Y) < 30 then
		local way = (place - one.place) * Vector3.new(1, 0, 1)
		local front = Vector3.new(-math.sin(one.look), 0, -math.cos(one.look))
		local inside = far < 6 or one.mind.target == target or way.Unit:Dot(front) >= math.cos(math.rad((kind.angle or 360) / 2))
		if inside then
			local answer = legs:sees(one.place + Vector3.new(0, kind.size.Y * 0.8, 0), place + Vector3.new(0, 1, 0))
			if answer == nil then
				return nil -- no ray left: this one thinks in the next step
			end
			sees = answer
		end
	end
	one.prey = place
	return { target = target, far = math.max(0, far - kind.size.X / 2), sees = sees, fromHome = flat(one.place - one.home) }
end

local function think(one: One, kind: Kind, now: number, all: { { player: Player, place: Vector3 } })
	local see = look(one, kind, all)
	if not see then
		one.thinkAt = now
		return
	end
	local before = one.state
	-- each at its own moment, or a thousand enemies think in the same step
	one.thinkAt = now + Brain.think(one.mind, kind, see, now) * (0.9 + math.random() * 0.2)
	one.state = one.mind.state
	if one.state == "strike" and before ~= "strike" and see.target and see.sees and see.far <= kind.reach * 1.25 then
		if options.struck then
			task.spawn(options.struck, one, see.target)
		else
			Damage.hit(see.target, kind.harm, nil, one.kind, one.place, Vector3.zero)
		end
	end
	if one.state == "rest" and kind.stroll and math.random() < 0.3 then
		local angle, far = math.random() * 2 * math.pi, math.random() * kind.stroll
		one.goal = one.home + Vector3.new(math.cos(angle) * far, 0, math.sin(angle) * far)
		one.mind.state, one.state = "walk", "walk"
	elseif one.state == "home" then
		one.goal = one.home
	elseif one.state ~= "walk" then
		one.goal = nil
	end
	local goal = one.goal or (if one.state == "chase" then one.prey else nil)
	if goal then
		legs:ahead(one, goal, kind.speed * 0.4 + 3)
	end
end

local function move(one: One, kind: Kind, dt: number, all: { { player: Player, place: Vector3 } })
	one.velocity = Vector3.zero
	local target, pace = one.mind.target, states:pace(one, os.clock())
	for _, entry in if target then all else {} do
		if entry.player == target then
			one.prey = entry.place -- the newest place, thinking happens more rarely
		end
	end
	if one.state == "chase" and target then
		if flat(one.prey - one.place) - kind.size.X / 2 > kind.reach * 0.7 then
			legs:move(one, one.prey, kind.speed * pace, kind.size.X, dt)
		end
	elseif one.goal then
		legs:move(one, one.goal, kind.speed * pace * (if one.state == "home" then 0.8 else 0.4), kind.size.X, dt)
		if one.goal and flat(one.goal - one.place) < 0.5 then
			one.goal = nil
			one.mind.state, one.state = "rest", "rest"
		end
	elseif target and one.state ~= "strike" then
		local way = one.prey - one.place
		one.look = math.atan2(-way.X, -way.Z)
	end
end

local function send()
	turn += 1
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local place = if character then character:GetPivot().Position else nil
		local near: { One } = if place then legs.grid:near(place.X, place.Z, SEEN) else {}
		for index = #near, 1, -1 do -- far ones every second time
			local one = near[index]
			if place and (one.id + turn) % 2 == 0 and flat(one.place - place) > CLOSE then
				near[index] = near[#near]
				near[#near] = nil
			end
		end
		for first = 1, math.min(#near, CrowdWire.MOST * 4), CrowdWire.MOST do
			lines.kitCrowd:send(player, wire.write(near, first, math.min(#near, first + CrowdWire.MOST - 1)))
		end
	end
end

local function step(dt: number)
	local now, all = os.clock(), prey()
	legs:begin()
	for id, one in list do
		if one.state == "down" then
			if now - one.downAt > 0.7 then
				Crowd.remove(id) -- long enough for every device to have heard of it
			end
		else
			local kind = kinds[one.kind]
			if states:pace(one, now) == 0 then
				one.velocity = Vector3.zero -- it sits: no thought, no step, and a blow it has begun comes to nothing
				if one.state == "swing" then
					one.mind.state, one.state = "chase", "chase"
				end
			else
				if now >= one.thinkAt then
					think(one, kind, now, all)
				end
				move(one, kind, dt, all)
			end
		end
	end
	send()
end

function Crowd.add(kind: string, place: Vector3, data: { [string]: any }?): One?
	local rules = kinds[kind]
	if not rules then
		error(`Crowd knows no kind "{kind}"`, 2)
	elseif many >= (options.most or 300) then
		return nil
	end
	repeat
		lastId = lastId % 65535 + 1
	until not list[lastId]
	local one: One = {
		id = lastId, kind = kind, place = place, look = math.random() * 2 * math.pi, velocity = Vector3.zero, turn = 0,
		life = rules.life, most = rules.life, state = "rest", mind = Brain.new(os.clock()), home = place, goal = nil,
		thinkAt = os.clock() + math.random() * 0.5, downAt = 0, sums = {}, data = data or {}, owner = Crowd, prey = place,
	}
	list[lastId] = one
	many += 1
	legs.grid:put(one, place.X, place.Z)
	return one
end

-- true when it hurt, and true when that was the end. The one who did it becomes the target.
function Crowd.hurt(id: number, amount: number, by: Player?, _how: string?, push: Vector3?): (boolean, boolean)
	local one = list[id]
	if not one or one.state == "down" or not (amount > 0 and amount < math.huge) then
		return false, false
	end
	one.life -= amount
	if by then
		one.sums[by] = (one.sums[by] or 0) + amount -- who helped, for shared rewards
	end
	if one.life <= 0 then
		one.life, one.downAt, one.state, one.mind.state = 0, os.clock(), "down", "down"
		if options.defeated then
			task.spawn(options.defeated, one, by)
		end
		return true, true
	end
	if push and push.Magnitude > 0 then
		legs:move(one, one.place + push, push.Magnitude / (kinds[one.kind].weight or 1), 1, STEP)
	end
	if one.state ~= "swing" and by then
		one.mind.target, one.mind.lost, one.mind.state, one.state, one.thinkAt = by, os.clock(), "chase", "chase", 0
	end
	return true, false
end

-- `factor` 0 sits, 0.5 is half as fast, up to 2. The strongest counts, they never add up.
function Crowd.pace(id: number, factor: number, seconds: number)
	local one = list[id]
	if one and factor == factor then
		states:put(one, "pace", seconds, os.clock(), math.clamp(factor, 0, 2))
	end
end

function Crowd.remove(id: number)
	local one = list[id]
	if one then
		states:forget(one)
		list[id] = nil
		many -= 1
		legs.grid:remove(one)
	end
end

function Crowd.clear()
	for id in table.clone(list) do
		Crowd.remove(id)
	end
end

function Crowd.near(place: Vector3, reach: number): { One }
	local found = {}
	for _, one: One in legs.grid:near(place.X, place.Z, reach) do
		if one.state ~= "down" then
			table.insert(found, one)
		end
	end
	return found
end

function Crowd.get(id: number): One?
	return list[id]
end

function Crowd.count(): number
	return many
end

-- Where they were at a moment, as boxes for Combat: the way back is short, so the speed is enough.
function Crowd.boxes(moment: number): { HitTest.Box }
	local back, boxes = workspace:GetServerTimeNow() - moment, {}
	for _, one in list do
		if one.state ~= "down" then
			local size = kinds[one.kind].size
			local place = one.place - one.velocity * back + Vector3.new(0, size.Y / 2, 0)
			table.insert(boxes, { who = one, room = 0.5, size = size, frame = CFrame.new(place) * CFrame.Angles(0, one.look, 0) })
		end
	end
	return boxes
end

function Crowd.start(enemies: any, given: Options?)
	Values.expect(enemies, { life = 30, harm = 8, size = Vector3.one * 3, speed = 11, sight = 60, reach = 5, every = 1.4 }, "Crowd")
	kinds, options = enemies, (given or {}) :: Options
	legs = Legs.new(options)
	wire, lines = CrowdWire.new(enemies), CrowdWire.lines()
	local last = os.clock()
	RunService.Heartbeat:Connect(function()
		local dt = os.clock() - last
		if dt >= STEP - 0.004 then
			last = os.clock()
			step(math.min(dt, STEP * 2)) -- after a pause of the server nobody jumps
		end
	end)
end

return Crowd

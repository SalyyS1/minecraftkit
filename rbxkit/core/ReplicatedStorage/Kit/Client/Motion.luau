--!strict
-- @part motion | moves figures of parts, creatures and real characters without any uploaded animation: idle, walk, wave, talk, swing ... | needs alive, clock, comfort, sums
--
--	local mai = Motion.on(workspace.World.Props.Person)
--	mai:play("idle")                          -- goes on until another long motion comes
--	mai:play("wave")                          -- once, on top; the legs go on with what they do
--	mai:hold("carry", true)                   -- lies on top until hold("carry", false)
--	mai:look(player.Character)                -- the head follows, never further than a neck can turn; nil = straight ahead
--	mai:walk(12)                              -- studs per second: feet do not slide; 0 = idle again
--
-- Creatures (Kit/Creatures) obey the same words: walk, look, hold("talk", true), play("hurt"), play("swing"), and their own poses
-- by hold: hold("sleep", true). A word that means nothing to a creature (wave, sit) only makes it say something with its body.
-- The list with all motions: data/motions.json. On the character of a player the motions lie on top of the ones Roblox plays.
-- It writes only Transform of AnimationConstraint or Motor6D, never C0 and never an Attachment, so it keeps working after the
-- change of all R15 joints on 18 February 2027. Every device moves its own picture; nothing of it goes over the network.
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local Alive = require("./Alive")
local Clock = require("./Clock")
local List = require("./Lists/Motions")
local Sums = require("./Sums")

type Pose = { [string]: Vector3 }
type Layer = { name: string, motion: any, at: number, weight: number, goal: number, once: boolean, over: (() -> ())? }
type Limb = { joint: string, pivot: CFrame, parts: { { part: BasePart, offset: CFrame, size: Vector3 } } }
type Rig = {
	kind: "parts" | "joints" | "creature", root: BasePart, scale: number, limbs: { [string]: Limb }, joints: { [string]: any }, turned: CFrame, foot: CFrame,
	count: number, animator: Animator?, elbows: boolean, lead: boolean, creature: Alive.Creature?,
}
export type Body = {
	model: Model, playing: string, speed: number,
	play: (self: Body, name: string, over: (() -> ())?) -> (), hold: (self: Body, name: string, on: boolean) -> (), stop: (self: Body) -> (),
	look: (self: Body, target: (Vector3 | Instance)?) -> (), walk: (self: Body, speed: number) -> (), put: (self: Body, place: CFrame) -> (), leave: (self: Body) -> (),
	rig: Rig, base: Layer?, old: Layer?, tops: { Layer }, goal: (Vector3 | Instance)?, neck: Vector3, at: CFrame?, rest: number, blend: number,
}

local Motion = {}
local JOINTS = { "turn", "body", "head", "armL", "armR", "foreL", "foreR", "legL", "legR", "shinL", "shinR", "move", "flat" }
local FADE = 0.18 -- seconds from one motion into the next
local FULL, SLOW, NONE = 70, 140, 260 -- studs: every picture, ten times a second, not at all
local bodies: { [Model]: Body } = {}

----------------------------------------------------------------------------------------------- reading the list

-- Soft curves through the points: [share, a, b, c]. Pure calculation.
local function track(points: { { number } }, t: number, loop: boolean?): Vector3
	local n = #points
	local before = points[1]
	if t <= before[1] or n == 1 then
		return Vector3.new(before[2], before[3] or 0, before[4] or 0)
	end
	for i = 2, n do
		local point = points[i]
		if t <= point[1] then
			local k = (t - before[1]) / math.max(point[1] - before[1], 1e-4)
			k = k * k * (3 - 2 * k)
			local a = Vector3.new(before[2], before[3] or 0, before[4] or 0)
			return a:Lerp(Vector3.new(point[2], point[3] or 0, point[4] or 0), k)
		end
		before = point
	end
	return Vector3.new(before[2], before[3] or 0, before[4] or 0)
end

-- The pose of one motion after `t` seconds: { armR = (x, z, y) in degrees, move = studs ... }. Pure calculation, for tests too.
function Motion.pose(name: string, t: number): Pose
	local motion = List.motions[name]
	if not motion then
		error(`There is no motion "{name}". The names stand in Kit/Client/Lists/Motions`, 2)
	end
	local share = if motion.loop then (t / motion.time) % 1 else math.clamp(t / motion.time, 0, 1)
	local pose: Pose = {}
	for joint, points in motion.joints do
		pose[joint] = track(points, share, motion.loop)
	end
	return pose
end

function Motion.has(name: string): boolean
	return List.motions[name] ~= nil
end

-- True for motions that go on until another one comes: idle, sit, look-around.
function Motion.loops(name: string): boolean
	return List.motions[name] ~= nil and List.motions[name].loop == true
end

-- Seconds until the blow of swing, chop, dig, cast lands: that is when Feel.moment has to come.
function Motion.hitAt(name: string): number
	local motion = List.motions[name]
	return motion and (motion.hit or motion.time * 0.5) or 0
end

----------------------------------------------------------------------------------------------- finding out what a model is

local SIDES: { [string]: string } = {
	LeftUpperArm = "armL", RightUpperArm = "armR", LeftLowerArm = "foreL", RightLowerArm = "foreR", LeftUpperLeg = "legL", RightUpperLeg = "legR", LeftLowerLeg = "shinL", RightLowerLeg = "shinR",
	Head = "head", UpperTorso = "body", LowerTorso = "turn", ["Left Arm"] = "armL", ["Right Arm"] = "armR", ["Left Leg"] = "legL", ["Right Leg"] = "legR", Torso = "turn",
}

local function jointed(model: Model, root: BasePart): Rig?
	local joints: { [string]: any } = {}
	local found = 0
	for _, one in model:GetDescendants() do
		if one:IsA("AnimationConstraint") or one:IsA("Motor6D") then
			local child = (one :: any).Part1
			local joint = child and SIDES[child.Name]
			if joint and not (joints[joint] and one:IsA("Motor6D")) then -- the new kind of joint wins
				joints[joint] = { joint = one, frame = ((one :: any).C0 :: CFrame).Rotation }
				found += 1
			end
		end
	end
	if found < 3 then
		return nil
	end
	local human = model:FindFirstChildOfClass("Humanoid")
	return {
		kind = "joints", root = root, scale = if human then math.max(human.HipHeight, 1) / 2 else 1, limbs = {}, joints = joints, turned = CFrame.identity, foot = CFrame.identity,
		count = 0, animator = human and human:FindFirstChildOfClass("Animator") or nil, elbows = joints.foreL ~= nil, lead = false,
	}
end

local HEADS = { Head = true, Hair = true, Hat = true, Helmet = true, Eye = true, Eyes = true, Ear = true, Bill = true, Beak = true, Comb = true, Nose = true, Horn = true, Mouth = true, Crown = true }
local ARMS = { Arm = true, Hand = true, Staff = true, Lamp = true, Rod = true, Broom = true, Tool = true }
local LEGS = { Leg = true, Shoe = true, Foot = true }

-- A figure of loose parts. Limbs are found by their names (Head, Arm, Hand, Leg, LeftArm ...) and by the side they are on.
local function loose(model: Model, root: BasePart): Rig
	local all: { BasePart } = {}
	local low: number, high: number = math.huge, -math.huge
	for _, part in model:GetDescendants() do
		if part:IsA("BasePart") then
			table.insert(all, part)
			low, high = math.min(low, part.Position.Y - part.Size.Y / 2), math.max(high, part.Position.Y + part.Size.Y / 2)
		end
	end
	-- Where is the front? The face says it; without a face the front of the main part counts.
	local turned = CFrame.identity
	local face = model:FindFirstChild("Face", true)
	if face and face:IsA("Decal") and face.Face == Enum.NormalId.Back then
		turned = CFrame.Angles(0, math.pi, 0)
	end
	if model:GetAttribute("Front") == "back" then
		turned = CFrame.Angles(0, math.pi, 0)
	end
	local flat = root.CFrame.LookVector * Vector3.new(1, 0, 1)
	local foot = CFrame.lookAlong(Vector3.new(root.Position.X, low, root.Position.Z), if flat.Magnitude > 0.05 then flat.Unit else -Vector3.zAxis) * turned
	local tall = math.max((high :: number) - (low :: number), 0.5)
	local head = model:FindFirstChild("Head", true)
	local neck = if head and head:IsA("BasePart") then foot:PointToObjectSpace(head.Position) - Vector3.new(0, head.Size.Y / 2, 0) else Vector3.new(0, tall * 0.8, 0)
	local person = model:FindFirstChild("Torso", true) ~= nil
	local shoulder, hip = if person then neck.Y * 0.95 else tall * 0.6, if person then neck.Y * 0.5 else tall * 0.4
	local limbs: { [string]: Limb } = {}
	local function limb(joint: string, pivot: Vector3): Limb
		local one = limbs[joint]
		if not one then
			one = { joint = joint, pivot = CFrame.new(pivot), parts = {} }
			limbs[joint] = one
		end
		return one
	end
	limb("body", Vector3.new(0, hip, 0))
	local widths: { [string]: number } = { L = tall * 0.28, R = tall * 0.28 }
	for _, part in all do
		if ARMS[part.Name] then
			local at = foot:PointToObjectSpace(part.Position)
			local side = if at.X < 0 then "L" else "R"
			widths[side] = math.min(widths[side], math.abs(at.X))
		end
	end
	for _, part in all do
		local offset = foot:ToObjectSpace(part.CFrame)
		local at, name = offset.Position, part.Name
		local side = if at.X < 0 then "L" else "R"
		local joint: string, pivot: Vector3 = "body", Vector3.new(0, hip, 0)
		if string.find(name, "^Left") then
			side = "L"
		elseif string.find(name, "^Right") then
			side = "R"
		end
		local kind = string.gsub(string.gsub(name, "^Left%s*", ""), "^Right%s*", "")
		if HEADS[kind] or (part.Parent and HEADS[part.Parent.Name]) then
			joint, pivot = "head", neck
		elseif ARMS[kind] then
			joint, pivot = "arm" .. side, Vector3.new((if side == "L" then -1 else 1) * widths[side], shoulder, 0)
		elseif LEGS[kind] or (person and at.Y < hip * 0.98 and math.abs(at.X) > 0.05 and part.Size.Y < tall * 0.5 and part.Size.X < tall * 0.3) then
			joint, pivot = "leg" .. side .. (if person then "" elseif at.Z < 0 then "F" else "B"), Vector3.new(at.X, math.min(hip, tall * 0.5), if person then 0 else at.Z)
		end
		table.insert(limb(joint, pivot :: Vector3).parts, { part = part, offset = offset, size = part.Size })
	end
	return {
		kind = "parts", root = root, scale = tall / 5.6, limbs = limbs, joints = {}, turned = turned, foot = foot, count = #all, animator = nil, elbows = false, lead = true,
	}
end

local function rigOf(model: Model): Rig?
	local root = model:FindFirstChild("HumanoidRootPart") or model.PrimaryPart or model:FindFirstChildWhichIsA("BasePart", true)
	if not root or not root:IsA("BasePart") then
		return nil
	end
	if model:GetAttribute("Creature") then
		local creature = Alive.learn(model)
		if not creature then
			return nil
		end
		return {
			kind = "creature", root = root, scale = creature.height / 5.6, limbs = {}, joints = {}, turned = CFrame.identity, foot = CFrame.identity,
			count = 0, animator = nil, elbows = false, lead = false, creature = creature,
		}
	end
	return jointed(model, root) or loose(model, root)
end

----------------------------------------------------------------------------------------------- mixing

local function place(goal: Vector3 | Instance): Vector3?
	if typeof(goal) == "Vector3" then
		return goal
	elseif not (goal :: Instance):IsDescendantOf(Workspace) then
		return nil
	end
	local head = (goal :: Instance):FindFirstChild("Head")
	if head and head:IsA("BasePart") then
		return head.Position
	elseif (goal :: Instance):IsA("PVInstance") then
		return (goal :: PVInstance):GetPivot().Position
	end
	return nil
end

local ZERO: Pose = {}
local function mix(body: Body, dt: number): (Pose, { [string]: number })
	local pose: Pose, sure: { [string]: number } = {}, {}
	local base = body.base
	if base then
		local motion = base.motion
		local rate = 1
		if motion.stride and body.speed > 0 then
			rate = body.speed / (motion.stride * math.max(body.rig.scale, 0.2) / motion.time)
		end
		base.at += dt * rate
		base.weight = math.min(1, base.weight + dt / FADE)
		local new = Motion.pose(base.name, base.at)
		local old = body.old
		if old and base.weight < 1 then
			old.at += dt
			local was = Motion.pose(old.name, old.at)
			for _, joint in JOINTS do
				if new[joint] or was[joint] then
					pose[joint] = (was[joint] or Vector3.zero):Lerp(new[joint] or Vector3.zero, base.weight)
				end
			end
		else
			body.old = nil
			for joint, value in new do
				pose[joint] = value
			end
		end
		for joint in pose do
			sure[joint] = 1
		end
	end
	for i = #body.tops, 1, -1 do
		local top = body.tops[i]
		top.at += dt
		if top.once and top.at >= top.motion.time - FADE and not top.motion.stay then
			top.goal = 0
		end
		local step = dt / FADE
		top.weight += math.clamp(top.goal - top.weight, -step, step)
		if top.goal == 0 and top.weight <= 0 then
			table.remove(body.tops, i)
			if top.over then
				task.spawn(top.over)
			end
		end
	end
	for _, top in body.tops do
		local k = top.weight * top.weight * (3 - 2 * top.weight)
		for joint, value in Motion.pose(top.name, top.at) do
			pose[joint] = (pose[joint] or Vector3.zero):Lerp(value, k)
			sure[joint] = math.max(sure[joint] or 0, k)
		end
	end
	return pose, sure
end

local function lookAt(body: Body, dt: number, foot: CFrame)
	local wanted = Vector3.zero
	local goal: Vector3? = nil
	if body.goal then
		goal = place(body.goal)
	end
	if goal then
		local head = foot.Position + Vector3.new(0, 4.6 * body.rig.scale, 0)
		local way = foot:VectorToObjectSpace(goal - head)
		local flat = math.sqrt(way.X * way.X + way.Z * way.Z)
		if flat > 0.3 and flat < 40 then
			local yaw = math.deg(math.atan2(way.X, -way.Z)) -- to the right
			if math.abs(yaw) < 115 then -- behind the back it gives up
				wanted = Vector3.new(math.clamp(math.deg(math.atan2(way.Y, flat)), -28, 34), 0, math.clamp(yaw, -68, 68))
			end
		end
	end
	body.neck = body.neck:Lerp(wanted, Sums.follow(6, dt))
end

-- Degrees of a joint as a rotation in the space of the character (front = -Z). side = -1 for the left half.
local function limbTurn(v: Vector3, side: number): CFrame
	return CFrame.Angles(0, 0, math.rad(v.Y) * side) * CFrame.Angles(0, -math.rad(v.Z) * side, 0) * CFrame.Angles(math.rad(v.X), 0, 0)
end
local function trunkTurn(v: Vector3): CFrame
	return CFrame.Angles(0, -math.rad(v.Z), 0) * CFrame.Angles(math.rad(v.X), 0, -math.rad(v.Y))
end

----------------------------------------------------------------------------------------------- writing it

local moved, frames = {} :: { BasePart }, {} :: { CFrame }

local function writeParts(body: Body, pose: Pose)
	local rig = body.rig
	local foot = body.at or rig.foot
	local s = rig.scale
	local move = pose.move or Vector3.zero -- right, up, forward
	local flat = (pose.flat or Vector3.zero).X
	local whole = foot * CFrame.new(move.X * s, move.Y * s, -move.Z * s) * trunkTurn(pose.turn or Vector3.zero)
	local hip = rig.limbs.body.pivot
	local trunk = whole * hip * trunkTurn((pose.body or Vector3.zero) + body.neck * 0.18) * hip:Inverse()
	local tall, wide = 1 - flat, 1 / math.sqrt(math.max(1 - flat, 0.3))
	local pressed = math.abs(flat) > 0.002
	for joint, limb in rig.limbs do
		local frame: CFrame
		if joint == "body" then
			frame = trunk
		elseif joint == "head" then
			frame = trunk * limb.pivot * trunkTurn((pose.head or Vector3.zero) + body.neck * 0.82) * limb.pivot:Inverse()
		elseif string.sub(joint, 1, 3) == "arm" then
			local left = joint == "armL"
			local bend = pose[if left then "foreL" else "foreR"] or Vector3.zero
			local v = (pose[joint] or Vector3.zero) + Vector3.new(bend.X * 0.62, bend.Y * 0.5, 0)
			-- Figures of the world kit already stand in a pose; the idle of the arms is laid on it as a small change.
			frame = trunk * limb.pivot * limbTurn(v, if left then -1 else 1) * limb.pivot:Inverse()
		else
			local left = string.sub(joint, 4, 4) == "L"
			local v = pose[if left then "legL" else "legR"] or Vector3.zero
			if string.sub(joint, 5, 5) == "B" then
				v = pose[if left then "legR" else "legL"] or Vector3.zero -- four legs go crosswise
			end
			frame = whole * limb.pivot * limbTurn(v, if left then -1 else 1) * limb.pivot:Inverse()
		end
		for _, one in limb.parts do
			local offset = one.offset
			if pressed then
				offset = CFrame.new(offset.Position * Vector3.new(wide, tall, wide)) * offset.Rotation
				local up = math.abs(offset.UpVector.Y)
				one.part.Size = one.size * (if up > 0.7 then Vector3.new(wide, tall, wide) elseif math.abs(offset.RightVector.Y) > 0.7 then Vector3.new(tall, wide, wide) else Vector3.new(wide, wide, tall))
			end
			table.insert(moved, one.part)
			table.insert(frames, frame * offset)
		end
	end
end

local function writeJoints(body: Body, pose: Pose, sure: { [string]: number })
	local rig = body.rig
	local own = rig.animator == nil or #(rig.animator :: Animator):GetPlayingAnimationTracks() == 0
	if rig.animator and (rig.animator :: Animator).EvaluationThrottled then
		return -- the engine skipped this picture; a second offset would add up
	end
	local s = rig.scale
	for joint, one in rig.joints do
		local turn: CFrame
		local weight = sure[joint] or 0
		if joint == "head" then
			turn = trunkTurn((pose.head or Vector3.zero) + body.neck * 0.82)
			weight = math.max(weight, if body.neck.Magnitude > 0.5 then 1 else 0)
		elseif joint == "body" then
			turn = trunkTurn((pose.body or Vector3.zero) + body.neck * 0.18)
			weight = math.max(weight, if body.neck.Magnitude > 0.5 then 1 else 0)
		elseif joint == "turn" then
			local move = pose.move or Vector3.zero
			turn = CFrame.new(move.X * s, move.Y * s, -move.Z * s) * trunkTurn(pose.turn or Vector3.zero)
			weight = math.max(weight, sure.move or 0)
		else
			turn = limbTurn(pose[joint] or Vector3.zero, if string.sub(joint, -1) == "L" then -1 else 1)
			if not rig.elbows and pose["fore" .. string.sub(joint, -1)] and string.sub(joint, 1, 3) == "arm" then
				turn *= CFrame.Angles(math.rad(pose["fore" .. string.sub(joint, -1)].X * 0.62), 0, 0)
			end
		end
		local laid = one.frame:Inverse() * turn * one.frame
		if own then
			one.joint.Transform = laid -- nobody else writes this joint
		elseif weight > 0.001 then
			local now = one.joint.Transform
			-- Looking and breathing lie on the pose of Roblox, arms of a motion take over.
			one.joint.Transform = if joint == "head" or joint == "body" or joint == "turn" then laid * now else now:Lerp(laid, weight)
		end
	end
end

local function step(body: Body, dt: number, now: number)
	local rig = body.rig
	local root = rig.root
	if not root.Parent then
		body:leave()
		return
	end
	local camera = Workspace.CurrentCamera
	local far = if camera then (camera.CFrame.Position - root.Position).Magnitude else 0
	if far > NONE then
		return
	elseif far > SLOW or (far > FULL and rig.kind == "parts") then
		body.rest += dt
		if body.rest < 0.1 then
			return
		end
		dt = body.rest
	end
	body.rest = 0
	local creature = rig.creature
	if creature then
		if body.at then
			root.CFrame = body.at * CFrame.new(0, root.Size.Y / 2, 0)
		end
		local goal = if body.goal then place(body.goal) else nil
		creature.wish, creature.talking = nil, false
		for _, top in body.tops do
			if top.name == "talk" and top.goal == 1 then
				creature.talking = true
			elseif top.goal == 1 then
				creature.wish = top.name
			end
		end
		Alive.step(creature, dt, if goal and (goal - root.Position).Magnitude < 40 then goal else nil, if body.at then 0 else body.speed)
		return
	end
	local foot = body.at or (if rig.kind == "parts" then rig.foot else root.CFrame)
	lookAt(body, dt, foot)
	local pose, sure = mix(body, dt)
	if rig.kind == "parts" then
		writeParts(body, pose)
	else
		writeJoints(body, pose, sure)
	end
end

local running = false
local counted = 0
local function start()
	if running then
		return
	end
	running = true
	Clock.each(function(dt, now)
		for model, body in bodies do
			if body.rig.kind == "parts" then
				step(body, dt, now)
			end
		end
		if #moved > 0 then
			Workspace:BulkMoveTo(moved, frames, Enum.BulkMoveMode.FireCFrameChanged)
			table.clear(moved)
			table.clear(frames)
		end
		if Clock.real - counted > 1 then -- parts of a figure may arrive later (streaming): look again
			counted = Clock.real
			for model, body in bodies do
				if body.rig.kind == "parts" and not body.at then
					local count = 0
					for _, part in model:GetDescendants() do
						if part:IsA("BasePart") then
							count += 1
						end
					end
					if count ~= body.rig.count then
						local fresh = rigOf(model)
						if fresh then
							body.rig = fresh
						end
					end
				end
			end
		end
	end, 10)
	RunService.PreSimulation:Connect(function(dt) -- after the Animator, before the physics
		local real = if Clock.standing then 0 else dt
		for _, body in bodies do
			if body.rig.kind ~= "parts" then
				local ok, problem = pcall(step, body, real, Clock.now)
				if not ok then
					warn(`Motion of {body.model.Name} stopped: {problem}`)
					body:leave()
				end
			end
		end
	end)
end

----------------------------------------------------------------------------------------------- one body

local function layer(name: string, once: boolean, over: (() -> ())?): Layer
	return { name = name, motion = List.motions[name], at = 0, weight = 0, goal = 1, once = once, over = over }
end

local BLOWS = { swing = true, chop = true, dig = true, cast = true }

-- What a word of the list means to a creature.
local function tell(body: Body, creature: Alive.Creature, name: string, over: (() -> ())?)
	local motion = List.motions[name]
	if not motion then
		error(`There is no motion "{name}". The names stand in Kit/Client/Lists/Motions`, 3)
	elseif motion.loop then
		body.playing = name -- standing, walking and breathing come from the way it goes
		return
	elseif name == "hurt" then
		creature.hitAt = os.clock()
	elseif BLOWS[name] then
		creature.strikeAt, creature.lands = os.clock(), math.max(Motion.hitAt(name), 0.1)
	else
		body:hold("talk", true)
		task.delay(0.9, body.hold, body, "talk", false)
	end
	if over then
		task.delay(motion.time, over)
	end
end

local function play(body: Body, name: string, over: (() -> ())?)
	if body.rig.creature then
		tell(body, body.rig.creature, name, over)
		return
	end
	local motion = List.motions[name]
	if not motion then
		error(`There is no motion "{name}". The names stand in Kit/Client/Lists/Motions`, 2)
	end
	if motion.loop then
		if body.base and body.base.name == name then
			return
		end
		body.old = body.base
		local new = layer(name, false, nil)
		if body.base and body.base.motion.stride and motion.stride then
			new.at = body.base.at / body.base.motion.time * motion.time -- from walk to run on the same foot
		end
		if not body.base then
			new.weight = 1
		end
		body.base = new
		body.playing = name
	else
		for _, top in body.tops do
			if top.name == name then
				top.at, top.goal, top.over = 0, 1, over
				return
			end
		end
		table.insert(body.tops, layer(name, true, over))
	end
end

local function hold(body: Body, name: string, on: boolean)
	local creature = body.rig.creature
	if creature and name ~= "talk" and not Alive.knows(creature, name) then
		if not List.motions[name] then
			error(`{body.model.Name} knows no pose "{name}".`, 2)
		end
		return -- it has no hands to carry with
	end
	for _, top in body.tops do
		if top.name == name then
			top.goal = if on then 1 else 0
			return
		end
	end
	if on then
		if not List.motions[name] and not creature then
			error(`There is no motion "{name}". The names stand in Kit/Client/Lists/Motions`, 2)
		end
		table.insert(body.tops, layer(name, false, nil))
	end
end

-- The same model gives the same body. nil when the model has no parts yet.
function Motion.on(model: Model): Body
	local known = bodies[model]
	if known then
		return known
	end
	local rig = rigOf(model)
	if not rig then
		error(`{model:GetFullName()} has no parts yet. Wait for its PrimaryPart first (streaming).`, 2)
	end
	local body: Body = {
		model = model, playing = "", speed = 0, rig = rig, base = nil, old = nil, tops = {}, goal = nil, neck = Vector3.zero, at = nil, rest = 0, blend = 0,
		play = play, hold = hold,
		stop = function(self: Body)
			self.base, self.old = nil, nil
			table.clear(self.tops)
			self.playing = ""
		end,
		look = function(self: Body, target: (Vector3 | Instance)?)
			self.goal = target
		end,
		walk = function(self: Body, speed: number)
			self.speed = speed
			if self.rig.creature then
				self.playing = if speed < 0.5 then "idle" else "walk"
				return
			end
			local legs = self.rig.kind == "joints" or self.rig.limbs.legL ~= nil
			local name = if speed < 0.5 then (if legs then "idle" else "breathe") elseif not legs then "hop" elseif speed > 15 * self.rig.scale then "run" else "walk"
			play(self, name)
		end,
		put = function(self: Body, frame: CFrame) -- figures of parts: where the foot stands
			self.at = frame
		end,
		leave = function(self: Body)
			bodies[self.model] = nil
			if self.rig.kind == "joints" and self.rig.animator == nil then
				for _, one in self.rig.joints do
					one.joint.Transform = CFrame.identity
				end
			end
		end,
	}
	bodies[model] = body
	model.Destroying:Connect(function()
		bodies[model] = nil
	end)
	start()
	return body
end

function Motion.count(): number
	local n = 0
	for _ in bodies do
		n += 1
	end
	return n
end

Motion.zero = ZERO
return Motion

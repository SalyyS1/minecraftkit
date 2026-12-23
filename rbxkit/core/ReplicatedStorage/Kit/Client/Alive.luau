--!strict
-- @part alive | the living body of a creature with joints: gait, breath, blinking, poses, blows; Motion works with it | needs creatures, gaits, sums
--
-- Games do not call it. They say Motion.on(cat):walk(8), :look(player.Character), :hold("talk", true), :hold("sleep", true).
-- The server can speak to every device at once through attributes of the model:
--	cat:SetAttribute("Pose", "sleep")                              -- a pose of its own list (see Creatures.about(id).poses), nil = normal
--	cat:SetAttribute("Talking", true)
--	cat:SetAttribute("Hit", workspace:GetServerTimeNow())          -- also "Strike" and "Fallen": the moment it happened
-- Walking needs no word: whoever moves the part Root sees the feet go with it.
--
-- It moves only joints, never the root, and never decides who was hit.
local Workspace = game:GetService("Workspace")
local Creatures = require("../Creatures")
local Gaits = require("./Gaits")
local Sums = require("./Sums")

type Eye = { part: BasePart, size: Vector3, clear: number }
export type Creature = {
	model: Model, root: BasePart, rig: any, joints: { [string]: Motor6D }, sums: { [string]: { number } }, eyes: { Eye }, scale: number, height: number, tall: number,
	seed: number, way: number, walk: number, last: Vector3, neck: string?, yaw: number, pitch: number,
	pose: string?, wish: string?, weight: number, talk: number, talking: boolean, hitAt: number, strikeAt: number, lands: number, blinkAt: number, blinking: boolean, shut: boolean,
}

local Alive = {}

-- nil when the model is no creature of the kit, or its pieces are not here yet.
function Alive.learn(model: Model): Creature?
	local id = model:GetAttribute("Creature")
	local rig = if type(id) == "string" then Creatures.about(id) else nil
	local root = model.PrimaryPart
	if not rig or not root then
		return nil
	end
	local joints: { [string]: Motor6D }, sums: { [string]: { number } }, eyes: { Eye } = {}, {}, {}
	for _, one in model:GetDescendants() do
		if one:IsA("Motor6D") then
			joints[one.Name], sums[one.Name] = one, { 0, 0, 0, 0, 0, 0 }
		elseif one:IsA("BasePart") and (one.Name == "LeftEye" or one.Name == "RightEye" or one.Name == "Shine" or one.Name == "Pupil") then
			table.insert(eyes, { part = one, size = one.Size, clear = one.Transparency })
		end
	end
	if not joints.Body then
		return nil
	end
	local height = (model:GetAttribute("Height") :: number?) or rig.height
	return {
		model = model, root = root, rig = rig, joints = joints, sums = sums, eyes = eyes, scale = height / rig.height, height = height, tall = joints.Body.C0.Position.Y + root.Size.Y / 2,
		seed = (root.Position.X * 7.3 + root.Position.Z * 3.1) % 17, way = 0, walk = 0, last = root.Position, yaw = 0, pitch = 0,
		neck = if joints.Head then "Head" elseif joints.RightStalk or joints.Stem or joints.Pot then nil else "Body",
		pose = nil, wish = nil, weight = 0, talk = 0, talking = false, hitAt = -9, strikeAt = -9, lands = Gaits.strikeAt, blinkAt = os.clock() + math.random() * 4, blinking = false, shut = false,
	}
end

function Alive.knows(one: Creature, pose: string): boolean
	return one.rig.poses ~= nil and one.rig.poses[pose] ~= nil
end

local function lids(one: Creature, shut: boolean)
	if one.shut == shut then
		return
	end
	one.shut = shut
	for _, eye in one.eyes do
		if eye.part.Name == "Shine" or eye.part.Name == "Pupil" then
			eye.part.Transparency = if shut then 1 else eye.clear
		else
			eye.part.Size = if shut then eye.size * Vector3.new(1, 0.12, 1) else eye.size
		end
	end
end

local function show(one: Creature, names: { string }?, yes: boolean)
	for _, name in names or {} do
		local piece = one.model:FindFirstChild(name)
		if piece and piece:IsA("BasePart") then
			piece.Transparency = if yes then 0 else 1
			for _, more in piece:GetChildren() do
				if more:IsA("BasePart") and more.Name == "Part" then
					more.Transparency = piece.Transparency
				end
			end
		end
	end
end

-- Some poses hide pieces or show others: a sleeping cat has closed eyes.
local function change(one: Creature, name: string?)
	local poses = one.rig.poses or {}
	local old, new = poses[one.pose or ""], poses[name or ""]
	if old then
		show(one, old.hide, true)
		show(one, old.show, false)
	end
	if new then
		show(one, new.hide, false)
		show(one, new.show, true)
	end
	for _, eye in one.eyes do
		eye.part.Transparency = if new and new.shut then 1 else eye.clear
	end
	one.pose = name
end

-- One picture. look: where it looks to, speed: how fast the caller says it goes when nobody moves the root.
function Alive.step(one: Creature, dt: number, look: Vector3?, speed: number)
	local sums = one.sums
	for _, sum in sums do
		for i = 1, 6 do
			sum[i] = 0
		end
	end
	local function add(name: string, rx: number, ry: number, rz: number, mx: number?, my: number?, mz: number?)
		local sum = sums[name]
		if sum then
			sum[1] += rx
			sum[2] += ry
			sum[3] += rz
			sum[4] += mx or 0
			sum[5] += my or 0
			sum[6] += mz or 0
		end
	end
	local model, server = one.model, Workspace:GetServerTimeNow()
	local at = one.root.Position
	local went = ((at - one.last) * Vector3.new(1, 0, 1)).Magnitude
	one.last = at
	if went > 12 then
		went = 0 -- it was put somewhere else
	elseif went < 1e-3 then
		went = speed * dt
	end
	one.way += went / one.scale
	local fast = if dt > 0 then went / dt / one.scale else 0
	one.walk += ((if fast > 0.6 then math.min(1, 0.45 + fast / 14) else 0) - one.walk) * math.min(1, dt * 9)

	local fallen = model:GetAttribute("Fallen") :: number?
	local wanted = (model:GetAttribute("Pose") :: string?) or one.wish
	if wanted == "" or (wanted and not Alive.knows(one, wanted)) then
		wanted = nil
	end
	-- never further than a neck can turn, never at somebody behind its back
	local yaw, pitch = 0, 0
	if look and not fallen and not wanted then
		local here = one.root.CFrame:PointToObjectSpace(look) - Vector3.new(0, one.height * 0.75, 0)
		local side = math.deg(math.atan2(-here.X, -here.Z))
		if math.abs(side) < 105 then
			yaw = math.clamp(side, -62, 62)
			pitch = math.clamp(math.deg(math.atan2(here.Y, Vector3.new(here.X, 0, here.Z).Magnitude)), -24, 24)
		end
	end
	local soft = Sums.follow(6, dt)
	one.yaw += (yaw - one.yaw) * soft
	one.pitch += (pitch - one.pitch) * soft

	if wanted ~= one.pose and (one.weight < 0.05 or one.pose == nil) then
		change(one, wanted)
		one.weight = 0
	end
	one.weight += ((if one.pose and one.pose == wanted then 1 else 0) - one.weight) * math.min(1, dt * 7)
	one.talk += ((if one.talking or model:GetAttribute("Talking") then 1 else 0) - one.talk) * math.min(1, dt * 8)

	local pose = (one.rig.poses or {})[one.pose or ""]
	local free = 1 - one.weight * 0.8 -- a sleeping cat still breathes a little
	local now = os.clock() % 3600
	Gaits.at(one.rig.motion or "", { time = if pose and pose.shut then now * 0.6 else now, way = one.way, walk = one.walk, talk = if one.talk > 0.02 then one.talk else 0, seed = one.seed, height = one.rig.height }, function(name, rx, ry, rz, mx, my, mz)
		add(name, rx * free, ry * free, rz * free, (mx or 0) * free, (my or 0) * free, (mz or 0) * free)
	end)
	local function lay(what: any, share: number)
		for name, piece in what or {} do
			if type(piece) == "table" and (piece.turn or piece.move) then
				local r, m = piece.turn or { 0, 0, 0 }, piece.move or { 0, 0, 0 }
				add(name, r[1] * share, r[2] * share, r[3] * share, m[1] * share, m[2] * share, m[3] * share)
			end
		end
	end
	lay(one.rig.stand, (1 - one.weight) * (1 - one.walk)) -- how it stands when nothing happens: a tilted head, a lifted hand
	lay(pose, one.weight)

	local hit, strike = model:GetAttribute("Hit") :: number?, model:GetAttribute("Strike") :: number?
	Gaits.hit(math.max(0, if hit then server - hit else os.clock() - one.hitAt), add)
	if strike then
		Gaits.strike(math.max(0, server - strike), add)
	else
		Gaits.strike(math.max(0, os.clock() - one.strikeAt) * Gaits.strikeAt / one.lands, add)
	end
	if fallen then
		Gaits.fall(math.max(0, server - fallen), one.tall / one.scale, add)
	end
	if one.neck then
		add(one.neck, one.pitch, if one.neck == "Body" then one.yaw * 0.5 else one.yaw, 0)
	end
	for _, stalk in { "RightStalk", "LeftStalk" } do
		add(stalk, one.pitch, one.yaw * 0.5, 0)
	end
	add("Screen", one.pitch * 0.6, one.yaw * 0.25, 0)

	for name, joint in one.joints do
		local sum = sums[name]
		joint.Transform = CFrame.new(sum[4] * one.scale, sum[5] * one.scale, sum[6] * one.scale) * CFrame.Angles(math.rad(sum[1]), math.rad(sum[2]), math.rad(sum[3]))
	end

	if fallen then
		lids(one, true)
	elseif not (pose and pose.shut) and now > one.blinkAt then
		one.blinking = not one.blinking
		one.blinkAt = now + (if one.blinking then 0.12 else 2.4 + math.random() * 3.6)
		lids(one, one.blinking)
	end
end

return Alive

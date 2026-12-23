--!strict
-- @part portrait | the face of a person or a creature for windows: always the same light and cut, six moods, no upload | needs creatures
--
--	Portrait.make("teapot", { mood = "surprised", size = 76 }).Parent = frame          -- a creature of the kit by its name
--	Portrait.make(marta, { mood = "happy", size = 76, ground = Color3.fromHex("#1C767E") })      -- somebody who stands in the world
--	Portrait.moods                                                                       -- calm, happy, sad, angry, surprised, shy
--
-- Screens/Talk takes `who` and `mood` and does it by itself. The picture is the figure itself through a small camera: head and
-- shoulders, a little from the side, light from the upper left. A mood is the head, the lids and the brows. The face of a dressed person
-- is a picture that cannot change, so there only the head speaks. It is a still picture: it is made once and costs nothing afterwards.
local Creatures = require("../Creatures")

export type Options = { mood: string?, size: number?, ground: Color3?, round: UDim? }
type Mood = { turn: Vector3, lids: number, brow: number?, lift: number? }

local Portrait = {}

-- turn: the head in degrees (down, to the side, tilted). lids: 1 open. brow: turned inwards when above 0; lift: how high it stands.
local MOODS: { [string]: Mood } = {
	calm = { turn = Vector3.new(0, 0, 0), lids = 1 },
	happy = { turn = Vector3.new(6, 0, -7), lids = 0.82, brow = -10, lift = 0.5 },
	sad = { turn = Vector3.new(-13, 6, 5), lids = 0.62, brow = -26, lift = 0.1 },
	angry = { turn = Vector3.new(-7, 0, 0), lids = 0.6, brow = 26, lift = -0.12 },
	surprised = { turn = Vector3.new(8, 0, 4), lids = 1.2, brow = -6, lift = 0.75 },
	shy = { turn = Vector3.new(-9, 24, 9), lids = 0.72, brow = -14, lift = 0.25 },
}
Portrait.moods = { "calm", "happy", "sad", "angry", "surprised", "shy" }

local function rot(turn: Vector3): CFrame
	return CFrame.Angles(0, math.rad(turn.Y), 0) * CFrame.Angles(math.rad(turn.X), 0, math.rad(turn.Z))
end

-- Turns the piece with the head, and everything that hangs on it.
local function bow(model: Model, id: string, mood: Mood)
	local rig = Creatures.about(id)
	local names, moved = {}, {} :: { [string]: CFrame }
	for _, piece in rig.pieces do
		names[piece.name] = piece
	end
	local lead = names.Head or names.Stem or names.Pot or names.Body
	local scale = (model:GetAttribute("Height") :: number) / rig.height
	local function vec(list: { number }?): Vector3
		return if list then Vector3.new(list[1], list[2], list[3]) * scale else Vector3.zero
	end
	for _, piece in rig.pieces do
		local rest = (rig.stand or {})[piece.name] or {}
		local r = rest.turn or { 0, 0, 0 }
		local own = CFrame.Angles(math.rad(r[1]), math.rad(r[2]), math.rad(r[3]))
		if piece == lead then
			own = rot(mood.turn)
		end
		local pivot = CFrame.new(vec(piece.pivot))
		local by = (moved[piece.parent or ""] or CFrame.identity) * CFrame.new(vec(rest.move)) * pivot * own * pivot:Inverse()
		moved[piece.name] = by
		local part = model:FindFirstChild(piece.name)
		if part and part:IsA("BasePart") then
			local function go(one: BasePart)
				one.CFrame = by * one.CFrame
				for _, child in one:GetChildren() do
					if child:IsA("BasePart") then
						go(child)
					end
				end
			end
			go(part)
		end
	end
end

-- Lids and brows on the eyes. Returns the middle between them.
local function look(model: Model, mood: Mood): Vector3?
	local eyes: { BasePart } = {}
	for _, one in model:GetDescendants() do
		if one:IsA("BasePart") and (one.Name == "LeftEye" or one.Name == "RightEye") then
			table.insert(eyes, one)
		end
	end
	if #eyes == 0 then
		return nil
	end
	local middle = Vector3.zero
	for _, eye in eyes do
		middle += eye.CFrame.Position / #eyes
	end
	for _, eye in eyes do
		local size = eye.Size
		eye.Size = Vector3.new(size.X, size.Y * mood.lids, size.Z)
		if mood.brow and eye.Material ~= Enum.Material.Neon then -- lights in a lamp have no brows
			local side = if #eyes == 1 then 0 elseif eye.CFrame.Position.X > middle.X then 1 else -1
			local brow = Instance.new("Part")
			brow.Name, brow.Color, brow.Material, brow.Anchored = "Brow", Color3.fromHex("#2A1F24"), Enum.Material.SmoothPlastic, true
			brow.Size = Vector3.new(size.X * 1.05, math.max(size.X * 0.15, 0.05), math.max(size.X * 0.22, 0.05))
			brow.CFrame = eye.CFrame.Rotation * CFrame.Angles(0, 0, math.rad(mood.brow * side)) + eye.CFrame.Position + eye.CFrame:VectorToWorldSpace(Vector3.new(0, size.Y * (0.54 + (mood.lift or 0) * 0.32), -size.Z * 0.3))
			brow.Parent = model
		end
	end
	return middle
end

-- The room that a head takes in the picture: the piece itself with what belongs to it, not what hangs on it.
local function extent(model: Model): (Vector3?, number?)
	local head = model:FindFirstChild("Head") or (if model:FindFirstChild("RightStalk") then model:FindFirstChild("Pot") else nil) or model:FindFirstChild("Body")
	if not head or not head:IsA("BasePart") then
		return nil, nil
	end
	local low, high = Vector3.one * math.huge, -Vector3.one * math.huge
	local function take(part: BasePart)
		local half, turn = part.Size / 2, part.CFrame.Rotation
		local x, y, z = turn.RightVector * half.X, turn.UpVector * half.Y, turn.LookVector * half.Z
		local reach = Vector3.new(math.abs(x.X) + math.abs(y.X) + math.abs(z.X), math.abs(x.Y) + math.abs(y.Y) + math.abs(z.Y), math.abs(x.Z) + math.abs(y.Z) + math.abs(z.Z))
		low, high = low:Min(part.CFrame.Position - reach), high:Max(part.CFrame.Position + reach)
	end
	take(head)
	for _, one in head:GetChildren() do
		if one:IsA("BasePart") and one.Name == "Part" then
			take(one)
		end
	end
	return (low + high) / 2, if head.Name == "Body" then high.X - low.X else math.max(high.X - low.X, high.Y - low.Y) -- of a body only the upper half counts
end

-- who: the name of a creature, or a model that stands in the world. nil when it has no body yet.
function Portrait.make(who: string | Model, options: Options?): Frame?
	local o: Options = options or {}
	local mood = MOODS[o.mood or "calm"] or error(`There is no mood "{o.mood}": {table.concat(Portrait.moods, ", ")}`, 2)
	local id = if type(who) == "string" then who else (who :: Model):GetAttribute("Creature")
	local size = o.size or 76
	local model: Model
	local face: Vector3?, high: number
	if type(id) == "string" and Creatures.has(id) then
		model = Creatures.make(id)
		local _, wide = extent(model) -- before the head turns: all moods get the same cut
		bow(model, id, mood)
		face = look(model, mood)
		local middle = extent(model)
		high = if wide then math.clamp(wide * 1.2, 1.4, 4.6) else 2.6
		face = if face and middle then face:Lerp(middle, 0.5) else middle or face -- the eyes a little above the middle, as in a photograph
	elseif typeof(who) == "Instance" then
		local source = who :: Model
		local head = source:FindFirstChild("Head", true)
		if not head or not head:IsA("BasePart") then
			return nil
		end
		local before = source.Archivable
		source.Archivable = true
		model = source:Clone()
		source.Archivable = before
		local new = model:FindFirstChild("Head", true) :: BasePart
		local neck = new.CFrame * CFrame.new(0, -new.Size.Y / 2, 0)
		local turned = neck * rot(mood.turn) * neck:Inverse()
		for _, one in model:GetDescendants() do -- hat, hair and beard go with the head
			if one:IsA("BasePart") and (one == new or one.Name == "Handle" and one.CFrame.Y > neck.Y - 0.3) then
				one.CFrame = turned * one.CFrame
			end
		end
		face, high = new.CFrame.Position, new.Size.Y * 2.2
		local back = model:GetPivot().Rotation:Inverse()
		face = back * (face - model:GetPivot().Position)
		model:PivotTo(CFrame.identity)
	else
		error(`Portrait: "{who}" is neither a creature of the kit nor a model`, 2)
	end
	for _, one in model:GetDescendants() do
		if one:IsA("BasePart") then
			one.Anchored = true
		elseif one:IsA("LuaSourceContainer") or one:IsA("Light") or one:IsA("BillboardGui") then
			one:Destroy()
		end
	end
	local frame = Instance.new("Frame")
	frame.Name, frame.Size, frame.BorderSizePixel, frame.BackgroundColor3 = "Portrait", UDim2.fromOffset(size, size), 0, o.ground or Color3.fromHex("#5C7C8A")
	local window = Instance.new("ViewportFrame")
	window.Name, window.Size, window.BackgroundTransparency, window.BorderSizePixel = "Picture", UDim2.fromScale(1, 1), 1, 0
	window.Ambient, window.LightColor, window.LightDirection = Color3.fromRGB(158, 154, 172), Color3.fromRGB(255, 240, 214), Vector3.new(0.7, -1, 0.9)
	for _, holder in { frame, window } :: { GuiObject } do
		if o.round then
			local corner = Instance.new("UICorner")
			corner.CornerRadius, corner.Parent = o.round, holder
		end
	end
	local goal = (face or Vector3.new(0, 2, 0)) - Vector3.new(0, high * 0.04, 0)
	local camera = Instance.new("Camera")
	camera.FieldOfView = 20
	local far = high / 2 / math.tan(math.rad(10))
	camera.CFrame = CFrame.lookAt(goal + Vector3.new(0.34, 0.12, -1).Unit * far, goal)
	camera.Parent, model.Parent, window.CurrentCamera = window, window, camera
	window.Parent = frame
	return frame
end

return Portrait

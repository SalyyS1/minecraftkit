--!strict
-- @part people | puts dressed people and the creatures of the kit into the world, by code or at the marks of the map | needs creatures
--
--	People.start()                                                          -- fills every mark: a part with the tag Npc and the attribute Id
--	local baker = People.placeAsync("bram", mark.CFrame)                    -- one by hand; feet stand on this point, the front is -Z
--	local cat = People.placeAsync("postcat", cframe, { size = 1.2, quiet = true })       -- a creature, the same way
--	People.names()                                                          -- who there is: ten people of a harbour town, twelve creatures
--
-- In world/make.luau: w:mark("Npc", { x = 12, z = -4, turn = 180, Id = "bram" }). On the device Figures.start() gives all of them life:
-- they breathe, look at players and say their line (attribute Lines). A talk or a shop: read the attribute Id in a ProximityPrompt.
-- Own people: People.start({ people = { { id = "nora", name = "Nora", ... } } }), written like those in Kit/Client/Lists/People.
-- Everybody has a habit one can see: habit = { often = "nod", every = 9 }, near = "hide" (close to a player), alone = "sleep".
-- pictures: the numbers of own clothes and faces once they are uploaded as images, { ["shirt-baker"] = 123456 }. Until then
-- everybody wears clothes that Roblox itself gives away. It makes no dialog and no shop.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local Creatures = require("@game/ReplicatedStorage/Kit/Creatures")
local LIST = require("@game/ReplicatedStorage/Kit/Client/Lists/People")

export type Options = { people: { any }?, pictures: { [string]: number }?, parent: Instance? }
export type Place = { size: number?, quiet: boolean?, parent: Instance? }

local TRIES = 3 -- Roblox does not always answer at the first call

local People = {}
local cast: { [string]: any } = {}
local pictures: { [string]: number } = LIST.pictures
for _, one in LIST.people do
	cast[one.id] = one
end

function People.names(): { string }
	local names = Creatures.names()
	for id in cast do
		table.insert(names, id)
	end
	table.sort(names)
	return names
end

-- What somebody wears, as Roblox wants it. nil for a name that nobody has.
function People.describe(id: string): HumanoidDescription?
	local who = cast[id]
	if not who then
		return nil
	end
	local clothes = Instance.new("HumanoidDescription")
	local body = LIST.bodies[who.body]
	if type(body) == "table" then
		clothes.Torso, clothes.LeftArm, clothes.RightArm, clothes.LeftLeg, clothes.RightLeg = body.Torso, body.LeftArm, body.RightArm, body.LeftLeg, body.RightLeg
	end
	local skin = Color3.fromHex(who.skin)
	clothes.HeadColor, clothes.TorsoColor, clothes.LeftArmColor, clothes.RightArmColor, clothes.LeftLegColor, clothes.RightLegColor = skin, skin, skin, skin, skin, skin
	for slot, ids in who.slots or {} do
		(clothes :: any)[slot .. "Accessory"] = table.concat(ids, ",")
	end
	if not pictures[who.shirt or ""] and who.free then
		clothes.Shirt = who.free.shirt
	end
	if not pictures[who.pants or ""] and who.free then
		clothes.Pants = who.free.pants
	end
	if who.scale then
		clothes.WidthScale, clothes.DepthScale, clothes.HeightScale, clothes.HeadScale = who.scale.width, who.scale.width, who.scale.height, who.scale.head or 1
	end
	clothes.UseAvatarSettings = false -- the avatar rules of a game are for players, not for its people
	return clothes
end

local function wear(model: Model, who: any)
	for class, name in { Shirt = who.shirt, Pants = who.pants } :: { [string]: string } do
		local number = pictures[name]
		if number then
			local old = model:FindFirstChildOfClass(class)
			if old then
				old:Destroy()
			end
			local cloth = Instance.new(class) :: any
			cloth[class .. "Template"] = `rbxassetid://{number}`
			cloth.Parent = model
		end
	end
	local head = model:FindFirstChild("Head")
	local face = head and head:FindFirstChildWhichIsA("Decal") -- the new moving heads have none; they keep their own face
	if face and pictures[who.face or ""] then
		face.Texture = `rbxassetid://{pictures[who.face]}`
	end
	for slot, ids in who.slots or {} do
		local colour = who.tint and who.tint[tostring(ids[1])]
		for _, one in if colour then model:GetChildren() else {} do
			local mesh = if one:IsA("Accessory") and one.AccessoryType.Name == slot then one:FindFirstChildWhichIsA("SpecialMesh", true) else nil
			if mesh then -- only hair and hats of the old kind can take a colour
				local c = Color3.fromHex(colour)
				mesh.VertexColor = Vector3.new(c.R, c.G, c.B)
			end
		end
	end
end

-- Puts the things of a person into the hand; what needs both hands hangs in front of the chest.
local function give(model: Model, who: any)
	for _, plan in who.hold or {} do
		local both = plan.hand == "Both"
		local hand = model:FindFirstChild(if both then "UpperTorso" else `{plan.hand}Hand`) :: BasePart?
		if not hand or not Creatures.has(plan.prop) then
			continue
		end
		local thing = Creatures.make(plan.prop, { size = plan.size, name = "Held" })
		thing:SetAttribute("Creature", nil) -- it hangs in a hand and needs no life of its own
		local core = thing.PrimaryPart :: BasePart
		core.Anchored = false
		local grip = hand:FindFirstChild(`{plan.hand}GripAttachment`) :: Attachment?
		local from = if both then CFrame.new(0, 0, -1.05) elseif grip then CFrame.new(grip.Position) else CFrame.new(0, -0.15, 0)
		local weld = Instance.new("Weld")
		weld.Part0, weld.Part1 = hand, core
		weld.C0 = from * CFrame.new(plan.at[1], plan.at[2], plan.at[3]) * CFrame.Angles(math.rad(plan.rot[1]), math.rad(plan.rot[2]), math.rad(plan.rot[3]))
		weld.C1 = CFrame.new(0, -core.Size.Y / 2, 0) -- the numbers of the list count from the point the thing stands on
		weld.Parent, thing.Parent = core, model
		if plan.hand == "Right" then
			model:SetAttribute("Hold", tostring(LIST.animations.hold)) -- Roblox's own raised right arm
		end
	end
end

local function person(id: string, who: any): Model?
	local clothes = People.describe(id) :: HumanoidDescription
	for try = 1, TRIES do
		local ok, made = pcall(function()
			return Players:CreateHumanoidModelFromDescriptionAsync(clothes, Enum.HumanoidRigType.R15)
		end)
		if ok then
			local model = made :: Model
			local human, root = model:FindFirstChildOfClass("Humanoid"), model:FindFirstChild("HumanoidRootPart")
			if human and root and root:IsA("BasePart") then
				human.DisplayDistanceType, human.HealthDisplayType = Enum.HumanoidDisplayDistanceType.None, Enum.HumanoidHealthDisplayType.AlwaysOff
				human.EvaluateStateMachine = false -- it stands, so it needs no physics of its own
				root.Anchored = true
				root.PivotOffset = CFrame.new(0, -human.HipHeight - root.Size.Y / 2, 0)
				model.PrimaryPart = root
			end
			wear(model, who)
			give(model, who)
			local moves = {}
			for _, name in who.gestures or {} do
				table.insert(moves, tostring(LIST.animations[name]))
			end
			model:SetAttribute("Idle", tostring(LIST.animations[who.idle or "idle"]))
			model:SetAttribute("Gestures", table.concat(moves, ","))
			return model
		elseif try == TRIES then
			warn(`[People] {who.name} could not be dressed: {made}`)
		else
			task.wait(try * 2)
		end
	end
	return nil
end

-- Waits for the clothes of a person. nil when nobody has this name, or when Roblox did not answer.
function People.placeAsync(id: string, at: CFrame, options: Place?): Model?
	local o: Place = options or {}
	local who = cast[id]
	local model: Model?
	if who then
		model = person(id, who)
	elseif Creatures.has(id) then
		who = Creatures.about(id)
		model = Creatures.make(id, { size = o.size })
	else
		warn(`[People] Nobody is called "{id}". There are: {table.concat(People.names(), ", ")}`)
		return nil
	end
	if not model then
		return nil
	end
	model.Name = who.name or who.title
	model:PivotTo(at)
	for _, part in model:GetDescendants() do
		if part:IsA("BasePart") then
			part.CanCollide, part.CanTouch = false, false
		end
	end
	model:SetAttribute("Id", id)
	if o.quiet then
		model:SetAttribute("Quiet", true)
	elseif who.says then
		model:SetAttribute("Lines", if type(who.says) == "table" then table.concat(who.says, "|") else who.says)
	end
	for when, what in who.habit or {} do -- HabitNear, HabitAlone, HabitOften, HabitEvery: Figures does it on every device
		if when ~= "say" then
			model:SetAttribute("Habit" .. string.upper(string.sub(when, 1, 1)) .. string.sub(when, 2), what)
		end
	end
	model:AddTag("Npc")
	model.Parent = o.parent or workspace
	return model
end

function People.start(options: Options?)
	local o: Options = options or {}
	for _, one in o.people or {} do
		cast[one.id] = one
	end
	pictures = o.pictures or pictures
	local function fill(mark: Instance)
		local id = mark:GetAttribute("Id")
		if mark:IsA("BasePart") and type(id) == "string" and (cast[id] or Creatures.has(id)) then
			local place: Place = { size = tonumber(mark:GetAttribute("Size")), quiet = mark:GetAttribute("Quiet") == true, parent = o.parent or mark.Parent }
			task.spawn(People.placeAsync, id, mark.CFrame * CFrame.new(0, -mark.Size.Y / 2, 0), place)
		end
	end
	for _, mark in CollectionService:GetTagged("Npc") do
		fill(mark)
	end
	CollectionService:GetInstanceAddedSignal("Npc"):Connect(fill)
end

return People

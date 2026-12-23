--!strict
-- @part footsteps | sound and dust of steps by the ground: grass, sand, snow, wood, stone, metal, water, for all players near by | needs clock, effects, sounds
--
--	Footsteps.start()          -- once, in the client. It turns down the one plastic step sound that Roblox plays for every ground.
--
-- A step comes after a fixed way, not after a fixed time, so it fits every speed. The own steps are louder than those of others;
-- dust only from a running speed on, and not further away than 60 studs. A hard landing gets its own sound and ring.
-- It reads Humanoid.FloorMaterial, so terrain and parts both work. Figures without a Humanoid (Kit/Client/Figures) step by themselves.
local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")
local Clock = require("./Clock")
local Effects = require("./Effects")
local Sounds = require("./Sounds")

local Footsteps = {}

local STRIDE = 5.4 -- studs between two steps of a body of normal size
local RUNS = 15 -- studs per second from which on dust flies
local HARD = 55 -- falling speed of a hard landing
local HEAR = 60

-- ground = { sound, colour of the dust or false }
local GRASS, SAND, EARTH, SNOW = { "grass", "#8FAF62" }, { "sand", "#E2CB94" }, { "sand", "#A98A64" }, { "snow", "#F2F7FF" }
local WOOD, STONE, METAL, WATER = { "wood", false }, { "stone", "#C9C4BB" }, { "metal", false }, { "water", "#CDEBFA" }
local GROUND: { [Enum.Material]: { any } } = {
	[Enum.Material.Grass] = GRASS, [Enum.Material.LeafyGrass] = GRASS, [Enum.Material.Sand] = SAND, [Enum.Material.Sandstone] = SAND, [Enum.Material.Ground] = EARTH,
	[Enum.Material.Mud] = EARTH, [Enum.Material.Snow] = SNOW, [Enum.Material.Glacier] = SNOW, [Enum.Material.Ice] = SNOW, [Enum.Material.Salt] = SNOW,
	[Enum.Material.Wood] = WOOD, [Enum.Material.WoodPlanks] = WOOD, [Enum.Material.Metal] = METAL, [Enum.Material.DiamondPlate] = METAL, [Enum.Material.CorrodedMetal] = METAL,
	[Enum.Material.Water] = WATER, [Enum.Material.Rock] = STONE, [Enum.Material.Slate] = STONE, [Enum.Material.Basalt] = STONE, [Enum.Material.Concrete] = STONE,
	[Enum.Material.Pavement] = STONE, [Enum.Material.Asphalt] = STONE, [Enum.Material.Brick] = STONE, [Enum.Material.Cobblestone] = STONE, [Enum.Material.Granite] = STONE,
	[Enum.Material.Marble] = STONE, [Enum.Material.Pebble] = STONE, [Enum.Material.Limestone] = STONE, [Enum.Material.CeramicTiles] = STONE, [Enum.Material.Plaster] = STONE,
}
local PLAIN = { "plain", false }

type Body = { model: Model, human: Humanoid, root: BasePart, way: number, foot: number, air: number, own: boolean }
local bodies: { [Player]: Body } = {}

-- The step sound of Roblox itself: silent, whether it is an old Sound or a new AudioPlayer.
local function hush(root: Instance)
	local function look(child: Instance)
		if child.Name == "Running" and (child:IsA("Sound") or child:IsA("AudioPlayer")) then
			(child :: any).Volume = 0
		end
	end
	for _, child in root:GetChildren() do
		look(child)
	end
	root.ChildAdded:Connect(look)
end

local function meet(player: Player, model: Model)
	local human = model:WaitForChild("Humanoid", 10)
	local root = model:WaitForChild("HumanoidRootPart", 10)
	if human and root and human:IsA("Humanoid") and root:IsA("BasePart") then
		hush(root)
		bodies[player] = { model = model, human = human, root = root, way = 0, foot = 1, air = 0, own = player == Players.LocalPlayer }
	end
end

local function step(body: Body, speed: number)
	local kind = GROUND[body.human.FloorMaterial] or PLAIN
	body.foot = -body.foot
	local size = body.human.HipHeight + body.root.Size.Y / 2
	local at = body.root.CFrame * CFrame.new(0.5 * body.foot, -size, 0)
	Sounds.play(`step-{kind[1]}`, at.Position, { volume = (if body.own then 1 else 0.6) * math.clamp(speed / 16, 0.4, 1.3) })
	if kind[2] and speed >= RUNS then
		Effects.play("step", at, { color = Color3.fromHex(kind[2]), sound = false, mine = body.own })
	end
end

local function everyPicture(dt: number)
	local camera = Workspace.CurrentCamera
	local eye = if camera then camera.CFrame.Position else Vector3.zero
	for player, body in bodies do
		if not body.model.Parent then
			bodies[player] = nil
			continue
		end
		local velocity = body.root.AssemblyLinearVelocity
		if (body.root.Position - eye).Magnitude > HEAR then
			continue
		end
		local onGround = body.human.FloorMaterial ~= Enum.Material.Air
		if not onGround then
			body.air = math.min(body.air, velocity.Y)
			body.way = STRIDE * 0.7 -- the first step comes soon after landing
			continue
		end
		if body.air < -HARD then
			local kind = GROUND[body.human.FloorMaterial] or PLAIN
			local foot = body.root.CFrame * CFrame.new(0, -(body.human.HipHeight + body.root.Size.Y / 2), 0)
			Effects.play("land", foot, { color = Color3.fromHex(kind[2] or "#D8D4CC"), mine = body.own })
		end
		body.air = 0
		local speed = Vector3.new(velocity.X, 0, velocity.Z).Magnitude
		if speed < 2 then
			body.way = STRIDE * 0.7
			continue
		end
		body.way += speed * dt
		local stride = STRIDE * math.clamp(speed / 18, 0.75, 1.5) -- who runs takes longer steps
		if body.way >= stride then
			body.way -= stride
			step(body, speed)
		end
	end
end

function Footsteps.start()
	local function follow(player: Player)
		player.CharacterAdded:Connect(function(model)
			meet(player, model)
		end)
		if player.Character then
			task.spawn(meet, player, player.Character)
		end
	end
	Players.PlayerAdded:Connect(follow)
	Players.PlayerRemoving:Connect(function(player)
		bodies[player] = nil
	end)
	for _, player in Players:GetPlayers() do
		follow(player)
	end
	Clock.each(everyPicture, 15)
end

return Footsteps

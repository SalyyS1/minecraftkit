-- The place of the tests: grass, stone, wood, a spawn. The server shows one effect to everybody.
local function part(name, size, at, material) local p = Instance.new("Part") p.Name, p.Size, p.CFrame, p.Anchored, p.Material, p.Parent = name, size, CFrame.new(at), true, material, workspace return p end
part("Ground", Vector3.new(400, 2, 400), Vector3.new(0, -1, 0), Enum.Material.Grass)
part("Stone", Vector3.new(40, 0.4, 40), Vector3.new(60, 0.2, 0), Enum.Material.Slate)
local spawnAt = Instance.new("SpawnLocation") spawnAt.Size, spawnAt.CFrame, spawnAt.Anchored, spawnAt.Parent = Vector3.new(8, 0.4, 8), CFrame.new(0, 0.2, 10), true, workspace
local EffectsRelay = require("@game/ServerScriptService/Kit/EffectsRelay")
EffectsRelay.start({ ["own-one"] = { kind = "small", radius = 3, time = 1, layers = { { name = "dot", class = "ParticleEmitter", picture = "glow", Emit = 3, Lifetime = 0.5, Radius = 1, Speed = 2, Transparency = { { 0, 0 }, { 1, 1 } } } } } })
workspace:SetAttribute("Ready", true)
game:GetService("ReplicatedStorage").ChildAdded:Connect(function() end)
workspace:GetAttributeChangedSignal("Ask"):Connect(function() end)
task.spawn(function()
	while true do
		task.wait(1)
		EffectsRelay.play("coin", Vector3.new(0, 3, 0), { color = Color3.fromRGB(80, 200, 255) })
		EffectsRelay.play("own-one", Vector3.new(4, 3, 0))
		EffectsRelay.play("explosion", Vector3.new(3000, 3, 0)) -- far away from everybody
	end
end)

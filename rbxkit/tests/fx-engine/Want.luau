--!strict
-- Helper of the tests in this folder: want(true, "what must hold"). Ground, player and camera are there when body() comes back.
local Players = game:GetService("Players")
local Want = { bad = 0, good = 0 }
function Want.that(holds: any, what: string)
	if holds then Want.good += 1 else Want.bad += 1 print("BAD " .. what) end
end
function Want.near(value: number, goal: number, far: number, what: string)
	Want.that(math.abs(value - goal) <= far, `{what}: {value} instead of {goal}`)
end
function Want.fails(call: () -> any, words: string, what: string)
	local ok, problem = pcall(call)
	Want.that(not ok and string.find(tostring(problem), words, 1, true) ~= nil, `{what}: {problem}`)
end
function Want.body(): (Model, Humanoid)
	if not game:IsLoaded() then game.Loaded:Wait() end
	local player = Players.LocalPlayer
	local character = player.Character or player.CharacterAdded:Wait()
	character:WaitForChild("HumanoidRootPart") character:WaitForChild("Head")
	task.wait(0.4)
	return character, character:FindFirstChildOfClass("Humanoid") :: Humanoid
end
-- A person of loose parts, looking to -Z.
function Want.person(at: Vector3): Model
	local man = Instance.new("Model")
	local function part(name: string, size: Vector3, offset: Vector3): Part
		local p = Instance.new("Part")
		p.Name, p.Size, p.CFrame, p.Anchored, p.CanCollide, p.Parent = name, size, CFrame.new(at + offset), true, false, man
		return p
	end
	man.PrimaryPart = part("Torso", Vector3.new(2, 2, 1), Vector3.new(0, 3, 0))
	part("Head", Vector3.one * 1.2, Vector3.new(0, 4.6, 0))
	for _, x in { -1, 1 } do part("Arm", Vector3.new(0.9, 2, 0.9), Vector3.new(x * 1.45, 3, 0)) part("Leg", Vector3.new(0.95, 2, 0.95), Vector3.new(x * 0.5, 1, 0)) end
	man.Parent = workspace
	return man
end
function Want.done() print(`END {Want.good} good {Want.bad} bad`) end
return Want

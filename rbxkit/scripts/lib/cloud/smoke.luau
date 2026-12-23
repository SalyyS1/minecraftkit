-- The first test of a place in the real engine (rbx cloud run without a file). It changes nothing.
-- It loads every shared module, looks for ground under every spawn and counts what arrived. Nothing falls and no player exists here.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")

local bad = {}
local function check(name: string, ok: boolean, say: string?)
	print((if ok then "ok   " else "BAD  ") .. name .. (if say then "  " .. say else ""))
	if not ok then
		table.insert(bad, name)
	end
end

local loaded, failed = 0, 0
local function load(root: Instance?)
	if not root then
		return
	end
	for _, module in root:GetDescendants() do
		-- Client code expects a player. It is tested by "rbx play".
		if module:IsA("ModuleScript") and not module:FindFirstAncestor("Client") then
			local ok, problem = pcall(require, module)
			loaded += 1
			if not ok then
				failed += 1
				print("BAD  " .. module:GetFullName() .. "  " .. tostring(problem))
			end
		end
	end
end
load(ReplicatedStorage:FindFirstChild("Shared"))
check("shared modules load", loaded > 0 and failed == 0, `{loaded - failed} of {loaded}`)

local servers = 0
for _, one in ServerScriptService:GetDescendants() do
	if one:IsA("Script") then
		servers += 1
	end
end
check("a server script exists", servers > 0, tostring(servers))

local spawns = {}
for _, one in workspace:GetDescendants() do
	if one:IsA("SpawnLocation") then
		table.insert(spawns, one)
	end
end
for _, one in CollectionService:GetTagged("Spawn") do
	if one:IsA("BasePart") and not table.find(spawns, one) then
		table.insert(spawns, one)
	end
end
check("a place to start exists", #spawns > 0, tostring(#spawns))
for index, spawn in spawns do
	local above = spawn.Position + Vector3.new(0, spawn.Size.Y / 2 + 6, 0)
	local hit = workspace:Raycast(above, Vector3.new(0, -60, 0))
	check(`ground under start {index}`, hit ~= nil, if hit then `{hit.Instance.Name}, {math.round(hit.Distance * 10) / 10} studs below` else "a player would fall")
end

local parts = 0
for _, one in workspace:GetDescendants() do
	if one:IsA("BasePart") then
		parts += 1
	end
end
local terrain = workspace:FindFirstChildOfClass("Terrain")
print(`     {parts} parts, {if terrain then terrain:CountCells() else 0} terrain cells, clock {game:GetService("Lighting").ClockTime}`)
print("     streaming " .. tostring(workspace.StreamingEnabled))
if #bad > 0 then
	error(`{#bad} of the checks failed: {table.concat(bad, ", ")}`, 0)
end
return { parts = parts, modules = loaded }

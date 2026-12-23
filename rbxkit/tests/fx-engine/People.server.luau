-- The server of the test about creatures and people: marks of the map are filled, one walks, one is hit and falls.
local People = require("@game/ServerScriptService/Kit/People")
local folder = Instance.new("Folder") folder.Name, folder.Parent = "Town", workspace
local function mark(id, x, z) local p = Instance.new("Part") p.Name, p.Size, p.CFrame, p.Anchored, p.Transparency, p.CanCollide = "Mark", Vector3.one, CFrame.new(x, 0.5, z), true, 1, false p:SetAttribute("Id", id) p:AddTag("Npc") p.Parent = folder end
mark("postcat", 6, 2) mark("bram", -6, 2) mark("nobody", 0, -30)
People.start()
for i, id in require("@game/ReplicatedStorage/Kit/Creatures").names() do People.placeAsync(id, CFrame.new(-60 + i * 9, 0, -30), { parent = folder, quiet = true }).Name = id end
local two = People.placeAsync("potling", CFrame.new(20, 0, 6), { parent = folder, size = 1.5, quiet = true }) two.Name = "Runner"
workspace:SetAttribute("Town", true)
task.wait(6)
for _ = 1, 60 do two:PivotTo(two:GetPivot() * CFrame.new(0, 0, -9 * task.wait())) end
folder.gull:SetAttribute("Talking", true) folder.potling:SetAttribute("Hit", workspace:GetServerTimeNow()) folder.snuff:SetAttribute("Fallen", workspace:GetServerTimeNow())

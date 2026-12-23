local Want = require("@game/ReplicatedStorage/Want")
local character, human = Want.body()
local CameraMoves = require("@game/ReplicatedStorage/Kit/Client/CameraMoves")
local Comfort = require("@game/ReplicatedStorage/Kit/Client/Comfort")
local camera = workspace.CurrentCamera local open = camera.FieldOfView
local function home(when: string) Want.that(camera.CameraType == Enum.CameraType.Custom and not CameraMoves.busy() and math.abs(camera.FieldOfView - open) < 0.01 and camera.CameraSubject ~= nil, `the camera is not home after {when}: {camera.CameraType}, {camera.FieldOfView}`) end
for i, at in { Vector3.new(40, 24, 40), Vector3.new(-30, 14, -10), Vector3.new(0, 8, 30) } do local v = Instance.new("Part") v.Anchored, v.Transparency, v.CFrame = true, 1, CFrame.lookAt(at, Vector3.zero) v:AddTag("View") v:SetAttribute("Order", i) v:SetAttribute("Text", "View " .. i) v.Parent = workspace end
local ends = {}
Want.that(CameraMoves.tour({ time = 2, done = function(whole) ends.tour = whole end }), "the tour finds the marks") task.wait(1) Want.that(CameraMoves.busy(), "the tour runs") task.wait(1.4) Want.that(ends.tour == true, "the tour ends by itself") home("a tour")
CameraMoves.tour({ time = 6, done = function(whole) ends.skip = whole end }) task.wait(1.3) human:Move(Vector3.new(1, 0, 0)) task.wait(0.3) human:Move(Vector3.zero) Want.that(ends.skip == false, "walking off skips the tour") home("a skip")
local stall = Want.person(Vector3.new(30, 0, 0)) CameraMoves.show(stall) task.wait(1) Want.that(CameraMoves.busy() and (camera.CFrame.Position - Vector3.new(30, 3, 0)).Magnitude < 25, "stands in front of the stall") CameraMoves.back() task.wait(0.1) home("the shop")
CameraMoves.show(stall) task.wait(0.3) stall:Destroy() task.wait(0.2) home("the stall was removed")
local boss = Want.person(Vector3.new(30, 0, -30)) CameraMoves.entrance(boss, { name = "The Tide King", time = 1.5, done = function() ends.boss = true end }) task.wait(2) Want.that(ends.boss, "the entrance ends") home("the boss")
for _, name in { "top", "side", "iso" } do CameraMoves.view(name) task.wait(0.4) Want.that(camera.CameraType == Enum.CameraType.Scriptable, name .. " holds the camera") end
for _, name in { "shoulder", "first", "normal" } do CameraMoves.view(name) task.wait(0.2) end home("other angles") Want.that(human.AutoRotate and human.CameraOffset == Vector3.zero, "the body turns by itself again")
CameraMoves.photo({ at = Vector3.new(0, 10, 30), look = Vector3.zero }) task.wait(0.1) local on = 0 for _, g in game.Players.LocalPlayer.PlayerGui:GetChildren() do if g:IsA("ScreenGui") and g.Enabled then on += 1 end end Want.that(on == 0, "nothing of the screen on a picture") CameraMoves.back() home("a picture")
Comfort.calm = true CameraMoves.tour({ time = 1.5 }) local last, moves = camera.CFrame.Position, 0 for _ = 1, 80 do task.wait() if (camera.CFrame.Position - last).Magnitude > 1e-3 then moves += 1 end last = camera.CFrame.Position end Want.that(moves <= 4, `calm motion: only cuts, but the camera moved in {moves} pictures`) Comfort.calm = false task.wait(0.5) home("a calm tour")
CameraMoves.view("top") human.Health = 0 task.wait(4.5) Want.that(workspace.CurrentCamera.CameraType == Enum.CameraType.Scriptable, "top view comes back after a death")
Want.done()

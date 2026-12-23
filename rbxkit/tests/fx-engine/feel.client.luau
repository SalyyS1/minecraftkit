local Want = require("@game/ReplicatedStorage/Want")
Want.body()
local Feel = require("@game/ReplicatedStorage/Kit/Client/Feel")
local Clock = require("@game/ReplicatedStorage/Kit/Client/Clock")
local Comfort = require("@game/ReplicatedStorage/Kit/Client/Comfort")
local Moments = require("@game/ReplicatedStorage/Kit/Client/Lists/Moments")
local thing = Want.person(Vector3.new(8, 0, -8)) local before = {}
for _, p in thing:GetChildren() do before[p] = { p.Size, p.CFrame } end
local gui = Instance.new("ScreenGui") gui.Parent = game.Players.LocalPlayer:WaitForChild("PlayerGui")
local label = Instance.new("TextLabel") label.Size, label.Position, label.Parent = UDim2.fromOffset(100, 40), UDim2.fromOffset(500, 20), gui
for name in Moments do
	for where, at in { thing = thing, place = Vector3.new(4, 1, -4), button = label } do local ok, problem = pcall(Feel.moment, name, at, { number = 1234 }) Want.that(ok, `{name} at a {where}: {problem}`) task.wait(0.5) end
end
task.wait(2.5) local moved = 0
for p, was in before do if (p.Size - was[1]).Magnitude > 1e-3 or (p.Position - was[2].Position).Magnitude > 1e-3 then moved += 1 end end
Want.that(moved == 0, `{moved} parts did not come back to their size and place`) Want.near(label.Rotation, 0, 0.01, "the shaken button stands straight")
local camera = workspace.CurrentCamera local still, open = camera.CFrame, camera.FieldOfView local far = 0
Feel.shake(1) Feel.kick(Vector3.new(0, 0, 1)) Feel.zoom(8) for _ = 1, 60 do task.wait() far = math.max(far, (camera.CFrame.Position - still.Position).Magnitude) end task.wait(1)
Want.that(far > 0.1 and far < 1.6, `a strong shake moves the camera {far} studs`) Want.near((camera.CFrame.Position - still.Position).Magnitude, 0, 1e-3, "the camera comes back") Want.near(camera.FieldOfView, open, 1e-3, "the view comes back")
Comfort.set("shake", 0) far = 0 Feel.shake(1) for _ = 1, 30 do task.wait() far = math.max(far, (camera.CFrame.Position - still.Position).Magnitude) end Want.near(far, 0, 1e-3, "no shake when it is switched off") Comfort.set("shake", 1) task.wait(1)
Feel.count(label, 40, 1290) task.wait(1) Want.that(label.Text == "1.29K", `the counter ends right: {label.Text}`)
local got, done = 0, false Feel.fly({ from = Vector3.new(4, 1, -4), to = label, count = 4, each = function(n) got = n end, done = function() done = true end }) task.wait(2) Want.that(got == 4 and done, `{got} of 4 coins arrive`)
for _ = 1, 6 do Feel.flash(thing) end task.wait() local n = 0 for _, d in workspace:GetChildren() do if d.Name == "Flash" then n += 1 end end Want.that(n <= 3, `{n} flashes in a second, more than three can hurt people`)
local opened = false Feel.wobble(thing, 0.4, 0.2, function() opened = true end) task.wait(0.2) Want.that(not opened, "it shakes first") task.wait(0.4) Want.that(opened, "then it opens")
Want.fails(function() Feel.moment("nothing") end, "There is no moment", "a wrong name is named") Clock.stop(5) task.wait(0.35) Want.that(not Clock.standing, "a hit stop never lasts longer than 0.2 s")
Want.done()

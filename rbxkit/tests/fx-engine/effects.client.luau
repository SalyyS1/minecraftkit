-- Every effect plays at a place, on a body and to a goal; nothing breaks, nothing stays, the budget holds.
local Want = require("@game/ReplicatedStorage/Want")
local character = Want.body()
local Effects = require("@game/ReplicatedStorage/Kit/Client/Effects")
local Comfort = require("@game/ReplicatedStorage/Kit/Client/Comfort")
local Clock = require("@game/ReplicatedStorage/Kit/Client/Clock")
local List = require("@game/ReplicatedStorage/Kit/Client/Lists/Effects")
Comfort.set("quality", "full")
local at, calls, dots = Vector3.new(0, 0, -10), 0, 0
for i, name in List.names do
	local long = if List.effects[name].holds then 0.4 else nil
	for _, one in { { at, { mine = true, time = long } }, { character, { mine = true, radius = 5, color = Color3.fromRGB(80, 160, 255), time = long } }, { at + Vector3.new(0, 3, 0), { to = Vector3.new(10, 3, -24), time = long } } } do
		local ok, problem = pcall(Effects.play, name, one[1], one[2])
		Want.that(ok, `{name}: {problem}`)
	end
	local now = Effects.count()
	calls, dots = math.max(calls, now.calls), math.max(dots, now.particles)
	task.wait(0.3)
end
task.wait(6)
local now = Effects.count()
Want.that(calls <= 66 and dots <= 680, -- the budget of own actions and one more effect
	 `the budget of all effects together: {calls} draw calls, {dots} things`)
Want.that(now.running == 0 and now.calls == 0 and now.particles < 0.01, `everything ends: {now.running} still run`)
local on = 0
for _, d in workspace.Effects:GetDescendants() do if d:IsA("ParticleEmitter") and d.Enabled then on += 1 end end
Want.that(on == 0, `{on} emitters are still switched on`)
-- a lasting effect rides along, ends when it is stopped, and ends when its body is gone
local box = Instance.new("Part") box.Anchored = true box.CFrame = CFrame.new(0, 3, -10) box.Parent = workspace
local fire = Effects.play("burn", box) task.wait(0.5)
Want.that(fire.playing, "burn goes on by itself") fire:stop() task.wait(3) Want.that(not fire.playing, "burn ends after stop")
fire = Effects.play("burn", box) task.wait(0.3) box:Destroy() task.wait(3) Want.that(not fire.playing, "burn ends with its body")
-- distance and settings
Want.that(not Effects.play("coin", Vector3.new(900, 0, 0)).playing, "nothing is drawn 900 studs away")
Want.that(Effects.play("danger-zone", Vector3.new(900, 0, 0)).playing, "a warning is always drawn")
Comfort.set("others", false) Want.that(not Effects.play("coin", at, { others = true }).playing, "effects of others can be switched off") Comfort.set("others", true)
Want.fails(function() Effects.play("nothing", at) end, "There is no effect", "a wrong name is named")
-- hit stop holds everything
Clock.stop(0.15) local before = Clock.now task.wait(0.08) Want.near(Clock.now, before, 0.001, "the clock stands") task.wait(0.3) Want.that(Clock.now > before, "the clock goes on")
-- the server shows effects to players near by, also own ones of the game
local heard = 0
Effects.start({ ["own-one"] = { kind = "small", radius = 3, time = 1, layers = { { name = "dot", class = "ParticleEmitter", picture = "glow", Emit = 3, Lifetime = 0.5, Radius = 1, Speed = 2, Transparency = { { 0, 0 }, { 1, 1 } } } } } })
task.wait(2.5)
for _, name in { "coin", "own-one", "explosion" } do local rig = workspace.Effects:FindFirstChild(name) if rig then heard += 1 end end
Want.that(workspace.Effects:FindFirstChild("own-one") ~= nil, "an own effect of the game arrives from the server")
-- what goes on by itself: tags in the world, weather around the camera, no rain under a roof
local Ambient = require("@game/ReplicatedStorage/Kit/Client/Ambient")
for i = 1, 14 do local p = Instance.new("Part") p.Anchored = true p.Size = Vector3.one p.CFrame = CFrame.new(i * 4 - 28, 3, -14) p:AddTag("Effect") p:SetAttribute("Effect", "torch") p.Parent = workspace end
local wrong = Instance.new("Part") wrong.Anchored = true wrong.CFrame = CFrame.new(0, 3, 0) wrong:AddTag("Effect") wrong:SetAttribute("Effect", "torhc") wrong.Parent = workspace
Ambient.start({ place = "place-hearth", weather = "rain" }) task.wait(1.5)
local function rains(): boolean for _, d in workspace.Effects:GetDescendants() do if d:IsA("ParticleEmitter") and d.Enabled and d:FindFirstAncestor("rain") then return true end end return false end
Want.that(Ambient.count().marks == 14 and Ambient.count().burning >= 6 and Ambient.count().burning <= 10, `the nearest of fourteen torches burn: {Ambient.count().burning} of {Ambient.count().marks}`) Want.that(Ambient.count().weather == "rain" and rains(), "it rains")
local eye = workspace.CurrentCamera.CFrame.Position local top = Instance.new("Part") top.Anchored = true top.Size = Vector3.new(60, 1, 60) top.CFrame = CFrame.new(eye + Vector3.new(0, 20, 0)) top.Parent = workspace task.wait(1.6) Want.that(not rains(), "no rain under a roof") top:Destroy() task.wait(1) Want.that(rains(), "rain again outside")
Ambient.weather(nil) for _, p in game:GetService("CollectionService"):GetTagged("Effect") do p:Destroy() end task.wait(1.5) Want.that(Ambient.count().burning == 0 and Ambient.count().marks == 0 and not rains(), `all is quiet again: {Ambient.count().burning}`)
Want.done()

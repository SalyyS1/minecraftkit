local Want = require("@game/ReplicatedStorage/Want")
local character, human = Want.body()
local Motion = require("@game/ReplicatedStorage/Kit/Client/Motion")
local Figures = require("@game/ReplicatedStorage/Kit/Client/Figures")
local List, Pets = require("@game/ReplicatedStorage/Kit/Client/Lists/Motions"), require("@game/ReplicatedStorage/Kit/Client/Lists/Figures")
local man = Want.person(Vector3.new(20, 0, 0)) local body = Motion.on(man) local arm = nil for _, p in man:GetChildren() do if p.Name == "Arm" and p.Position.X > 20 then arm = p end end
for name, motion in List.motions do
	local ok, problem = pcall(function() body:play(name) end) Want.that(ok, `{name}: {problem}`) task.wait(math.min(motion.time, 0.5))
	for _, p in man:GetChildren() do Want.that((p.Position - Vector3.new(20, 3, 0)).Magnitude < 7, `{name} throws the {p.Name} away`) end
end
body:stop() body:play("idle") task.wait(0.4) body:play("wave") task.wait(0.9) Want.that(arm.Position.Y > 3.6, "the hand goes up") task.wait(1.6) Want.near(arm.Position.Y, 3, 0.15, "and down again") Want.that(#body.tops == 0, "a motion that is over leaves the figure")
body:walk(8) Want.that(body.playing == "walk", "walks") body:walk(22) Want.that(body.playing == "run", "runs") body:walk(0) Want.that(body.playing == "idle", "stands")
body:look(Vector3.new(30, 4.6, -10)) task.wait(1) Want.that(man.Head.CFrame.LookVector.X > 0.4, "the head turns to the right") body:look(Vector3.new(20, 4.6, 30)) task.wait(1) Want.near(man.Head.CFrame.LookVector.X, 0, 0.1, "nobody looks behind his own back") body:look(nil)
local me = Motion.on(character) Want.that(me.rig.kind == "joints" and me.rig.joints.armR.joint.ClassName == "AnimationConstraint", "a real character has the new joints")
me:hold("carry", true) task.wait(0.6) local lift = math.deg((me.rig.joints.armL.joint.Transform:ToEulerAnglesXYZ())) Want.near(lift, 71, 6, "the arms carry") me:hold("carry", false) task.wait(0.8) Want.near(math.deg((me.rig.joints.armL.joint.Transform:ToEulerAnglesXYZ())), 0, 8, "and let go")
for name in Pets do local m = Figures.make(name) Want.that(m.PrimaryPart ~= nil and #m:GetChildren() <= 60 and (m:GetPivot().Position).Magnitude < 1e-4, `{name} has a body, few parts and its pivot at the feet`) m:Destroy() end
Figures.pets() game.Players.LocalPlayer:SetAttribute("Pets", "cat,ghost,nonsense,slime") human:MoveTo(Vector3.new(60, 0, 10)) task.wait(3.2) Want.that(Figures.count().pets == 3, "three pets, the wrong name is left out")
for _, pet in workspace.Figures:GetChildren() do Want.that((pet:GetPivot().Position - character:GetPivot().Position).Magnitude < 14, `{pet.Name} stays near its owner`) end
game.Players.LocalPlayer:SetAttribute("Pets", "") task.wait(0.2) Want.that(Figures.count().pets == 0, "pets are put away")
local marta = Want.person(character:GetPivot().Position * Vector3.new(1, 0, 1) + Vector3.new(0, 0, -6)) marta:AddTag("Npc") marta:SetAttribute("Lines", "Fresh fish!") Figures.start() task.wait(1.2) Want.that(game.Players.LocalPlayer.PlayerGui:FindFirstChild("SpeechBubble") ~= nil, "an Npc talks when somebody comes near") task.wait(3.5) Want.that(game.Players.LocalPlayer.PlayerGui:FindFirstChild("SpeechBubble") == nil, "and stops")
local ended = false Figures.march(man, { Vector3.zero, Vector3.new(0, 0, -20) }, workspace:GetServerTimeNow(), 10, function() ended = true end) task.wait(1) Want.near(man:GetPivot().Position.Z, -10, 1.5, "marches by the clock of the server") task.wait(1.5) Want.that(ended, "arrives")
Want.done()
